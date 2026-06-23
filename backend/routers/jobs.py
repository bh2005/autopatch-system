import asyncio
import uuid

from aiosqlite import Connection
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
)

from app.logger import get_logger
from app.rate_limiter import (
    get_user_key,
    limiter,
)
from audit import log_action
from cve_runner import run_cve_job
from database import get_db
from deps import (
    CurrentUser,
    get_current_user,
    require_admin,
    require_not_viewer,
)
from patch_runner import (
    cancel_job,
    run_dryrun,
    run_patch_job,
    running_job_ids,
)
from schemas import JobCreate

log = get_logger(__name__)

router = APIRouter(prefix="/jobs", tags=["jobs"])


async def _permitted_host_ids(user: CurrentUser, db: Connection) -> list[int] | None:
    if user.role in ("admin", "viewer"):
        return None
    async with db.execute("SELECT host_id FROM UserHostPermissions WHERE user_id=?", (user.id,)) as cur:
        rows = await cur.fetchall()
    return [r["host_id"] for r in rows]


@router.get("")
async def list_jobs(
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    ids = await _permitted_host_ids(user, db)
    if ids is None:
        async with db.execute("SELECT * FROM PatchJobs ORDER BY created_at DESC LIMIT 20") as cur:
            rows = await cur.fetchall()
    elif ids:
        placeholders = ",".join("?" * len(ids))
        async with db.execute(
            f"""SELECT DISTINCT j.* FROM PatchJobs j
                JOIN PatchResults r ON r.job_id = j.id
                WHERE r.host_id IN ({placeholders})
                ORDER BY j.created_at DESC LIMIT 20""",
            ids,
        ) as cur:
            rows = await cur.fetchall()
    else:
        rows = []
    return [dict(r) for r in rows]


@router.get("/running/ids")
def running_jobs():
    return running_job_ids()


@router.get("/{job_id}")
async def get_job(
    job_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT * FROM PatchJobs WHERE id=?", (job_id,)) as cur:
        job = await cur.fetchone()
    if not job:
        raise HTTPException(404, "Job not found")

    ids = await _permitted_host_ids(user, db)
    if ids is not None and not ids:
        results = []
    elif ids is not None:
        placeholders = ",".join("?" * len(ids))
        async with db.execute(
            f"""SELECT pr.*, h.hostname, h.ip, h.os_type
                FROM PatchResults pr JOIN Hosts h ON h.id = pr.host_id
                WHERE pr.job_id=? AND pr.host_id IN ({placeholders})""",
            [job_id, *ids],
        ) as cur:
            results = [dict(r) for r in await cur.fetchall()]
    else:
        async with db.execute(
            """SELECT pr.*, h.hostname, h.ip, h.os_type
               FROM PatchResults pr JOIN Hosts h ON h.id = pr.host_id
               WHERE pr.job_id=?""",
            (job_id,),
        ) as cur:
            results = [dict(r) for r in await cur.fetchall()]

    return {**dict(job), "results": results}


@router.post("", status_code=201)
@limiter.limit("10/minute", key_func=get_user_key)
async def create_job(
    request: Request,
    body: JobCreate,
    user: CurrentUser = Depends(require_not_viewer),
    db: Connection = Depends(get_db),
):
    hosts = await _resolve_hosts(body, user, db)
    if not hosts:
        raise HTTPException(400, "Keine passenden Hosts gefunden")

    await db.execute(
        """INSERT INTO PatchJobs (name, job_type, scan_method, target_type, target_value, triggered_by, playbook_id)
           VALUES (?,?,?,?,?,?,?)""",
        (
            body.name,
            body.job_type,
            body.scan_method,
            body.target_type,
            body.target_value,
            user.username,
            body.playbook_id,
        ),
    )
    await db.commit()
    async with db.execute("SELECT last_insert_rowid() AS id") as cur:
        job_id = (await cur.fetchone())["id"]

    for h in hosts:
        await db.execute("INSERT INTO PatchResults (job_id, host_id) VALUES (?,?)", (job_id, h["id"]))
    await db.commit()

    log_action(
        "job_create",
        user_id=user.id,
        username=user.username,
        resource_type="job",
        resource_id=str(job_id),
        detail=(
            f"name={body.name} type={body.job_type} method={body.scan_method} "
            f"target={body.target_type}/{body.target_value} hosts={len(hosts)}"
        ),
    )
    if body.job_type == "cve_check":
        asyncio.create_task(run_cve_job(job_id, hosts, body.scan_method))
    elif body.job_type == "lynis":
        playbook_id = body.playbook_id
        if not playbook_id:
            async with db.execute(
                "SELECT id FROM Playbooks WHERE name='Lynis Audit' ORDER BY id LIMIT 1"
            ) as cur:
                row = await cur.fetchone()
            playbook_id = row[0] if row else None
        asyncio.create_task(run_patch_job(job_id, hosts, playbook_id))
    else:
        asyncio.create_task(run_patch_job(job_id, hosts, body.playbook_id))
    log.info("job created", job_id=job_id, user=user.username, hosts=len(hosts), job_type=body.job_type)
    return {"id": job_id}


@router.put("/{job_id}")
async def rename_job(
    job_id: int,
    body: dict,
    user: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    name = (body.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "Name darf nicht leer sein")
    async with db.execute("SELECT id FROM PatchJobs WHERE id=?", (job_id,)) as cur:
        if not await cur.fetchone():
            raise HTTPException(404, "Job not found")
    await db.execute("UPDATE PatchJobs SET name=? WHERE id=?", (name, job_id))
    await db.commit()
    log_action(
        "job_update",
        user_id=user.id,
        username=user.username,
        resource_type="job",
        resource_id=str(job_id),
        detail=f"name={name}",
    )
    return {"id": job_id, "name": name}


@router.delete("/{job_id}", status_code=204)
async def delete_job(
    job_id: int,
    force: bool = Query(False, description="Auch laufende/ausstehende Jobs löschen (Admin-Override)"),
    user: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT status FROM PatchJobs WHERE id=?", (job_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Job not found")
    if not force and row["status"] in ("pending", "running"):
        raise HTTPException(409, "Laufende oder ausstehende Jobs können nicht gelöscht werden")
    await db.execute("DELETE FROM PatchResults WHERE job_id=?", (job_id,))
    await db.execute("DELETE FROM PatchJobs WHERE id=?", (job_id,))
    await db.commit()
    log_action(
        "job_delete",
        user_id=user.id,
        username=user.username,
        resource_type="job",
        resource_id=str(job_id),
        detail=f"forced={force}, was_status={row['status']}",
    )
    log.info("job deleted", job_id=job_id, user=user.username, forced=force)


@router.post("/{job_id}/cancel", status_code=200)
async def cancel_job_endpoint(
    job_id: int,
    user: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT status FROM PatchJobs WHERE id=?", (job_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Job not found")
    if row["status"] not in ("running", "pending"):
        raise HTTPException(409, f"Job ist nicht aktiv (status={row['status']})")
    killed = await cancel_job(job_id)
    log_action(
        "job_cancel",
        user_id=user.id,
        username=user.username,
        resource_type="job",
        resource_id=str(job_id),
        detail=f"killed={killed}",
    )
    log.info("job cancelled", job_id=job_id, user=user.username, killed=killed)
    return {"id": job_id, "status": "failed", "killed": killed}


@router.post("/dryrun", status_code=202)
@limiter.limit("10/minute", key_func=get_user_key)
async def start_dryrun(
    request: Request,
    body: JobCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    """Dry-Run: prüft verfügbare Updates ohne zu patchen. Logs per WebSocket (type=dryrun_log)."""
    hosts = await _resolve_hosts(body, user, db)
    if not hosts:
        raise HTTPException(400, "Keine passenden Hosts gefunden")
    run_id = str(uuid.uuid4())[:8]
    asyncio.create_task(run_dryrun(run_id, hosts))
    log.info("dryrun requested", run_id=run_id, user=user.username, hosts=len(hosts))
    return {"run_id": run_id}


async def _resolve_hosts(body: JobCreate, user: CurrentUser, db: Connection) -> list[dict]:
    if body.target_type == "all":
        q, args = "SELECT * FROM Hosts WHERE enabled=1", ()
    elif body.target_type == "group":
        q, args = "SELECT * FROM Hosts WHERE enabled=1 AND group_name=?", (body.target_value,)
    else:
        q, args = "SELECT * FROM Hosts WHERE enabled=1 AND id=?", (body.target_value,)

    async with db.execute(q, args) as cur:
        rows = [dict(r) for r in await cur.fetchall()]

    if user.role == "user":
        async with db.execute("SELECT host_id FROM UserHostPermissions WHERE user_id=?", (user.id,)) as cur:
            allowed = {r["host_id"] for r in await cur.fetchall()}
        rows = [r for r in rows if r["id"] in allowed]

    return rows
