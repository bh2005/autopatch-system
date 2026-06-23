import asyncio
from typing import (
    Literal,
    Optional,
)

from aiosqlite import Connection
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)
from pydantic import BaseModel

from cve_runner import run_cve_job
from database import get_db
from deps import (
    CurrentUser,
    require_admin,
)
from patch_runner import run_patch_job
from scheduler import calc_next_run

router = APIRouter(prefix="/scheduler", tags=["scheduler"])


class ScheduledJobCreate(BaseModel):
    name: str
    job_type: Literal["patch", "cve_check"] = "patch"
    scan_method: Literal["osv", "trivy"] = "osv"
    cron_expr: str
    target_type: Literal["host", "group", "all"]
    target_value: Optional[str] = None
    enabled: int = 1
    playbook_id: Optional[int] = None


class ScheduledJobUpdate(BaseModel):
    name: Optional[str] = None
    job_type: Optional[Literal["patch", "cve_check"]] = None
    scan_method: Optional[Literal["osv", "trivy"]] = None
    cron_expr: Optional[str] = None
    target_type: Optional[Literal["host", "group", "all"]] = None
    target_value: Optional[str] = None
    enabled: Optional[int] = None
    playbook_id: Optional[int] = None


@router.get("")
async def list_scheduled(db: Connection = Depends(get_db), _: CurrentUser = Depends(require_admin)):
    async with db.execute("SELECT * FROM ScheduledJobs ORDER BY name") as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@router.post("", status_code=201)
async def create_scheduled(
    body: ScheduledJobCreate,
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    try:
        next_run = calc_next_run(body.cron_expr)
    except Exception:
        raise HTTPException(400, f"Ungültiger Cron-Ausdruck: {body.cron_expr!r}")

    await db.execute(
        "INSERT INTO ScheduledJobs"
        " (name, job_type, scan_method, cron_expr, target_type, target_value,"
        " enabled, next_run, playbook_id, created_by)"
        " VALUES (?,?,?,?,?,?,?,?,?,?)",
        (
            body.name,
            body.job_type,
            body.scan_method,
            body.cron_expr,
            body.target_type,
            body.target_value,
            body.enabled,
            next_run,
            body.playbook_id,
            actor.id,
        ),
    )
    await db.commit()
    async with db.execute("SELECT last_insert_rowid() AS id") as cur:
        row = await cur.fetchone()
    return {"id": row["id"], "cron_expr": body.cron_expr, "next_run": next_run}


@router.put("/{sj_id}")
async def update_scheduled(
    sj_id: int,
    body: ScheduledJobUpdate,
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    # exclude_unset=True: only process fields explicitly sent in the request
    # so playbook_id=null clears it, but omitting playbook_id leaves it unchanged
    fields = {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None or k == "playbook_id"}
    if "cron_expr" in fields:
        try:
            fields["next_run"] = calc_next_run(fields["cron_expr"])
        except Exception:
            raise HTTPException(400, f"Ungültiger Cron-Ausdruck: {fields['cron_expr']!r}")
    if not fields:
        raise HTTPException(400, "Keine Felder zum Aktualisieren")
    sets = ", ".join(f"{k}=?" for k in fields)
    await db.execute(f"UPDATE ScheduledJobs SET {sets} WHERE id=?", (*fields.values(), sj_id))
    await db.commit()
    return {"ok": True}


@router.delete("/{sj_id}", status_code=204)
async def delete_scheduled(
    sj_id: int,
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    await db.execute("DELETE FROM ScheduledJobs WHERE id=?", (sj_id,))
    await db.commit()


@router.post("/{sj_id}/run", status_code=201)
async def run_scheduled_now(
    sj_id: int,
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    """Führt einen geplanten Job sofort aus, unabhängig vom Cron-Zeitplan."""
    async with db.execute("SELECT * FROM ScheduledJobs WHERE id=?", (sj_id,)) as cur:
        sj = await cur.fetchone()
    if not sj:
        raise HTTPException(404, "Scheduled job not found")

    if sj["target_type"] == "all":
        q, args = "SELECT * FROM Hosts WHERE enabled=1", ()
    elif sj["target_type"] == "group":
        q, args = "SELECT * FROM Hosts WHERE enabled=1 AND group_name=?", (sj["target_value"],)
    else:
        q, args = "SELECT * FROM Hosts WHERE enabled=1 AND id=?", (sj["target_value"],)

    async with db.execute(q, args) as cur:
        hosts = [dict(r) for r in await cur.fetchall()]
    if not hosts:
        raise HTTPException(400, "Keine passenden Hosts gefunden")

    job_name = f"{sj['name']} (manuell)"
    await db.execute(
        "INSERT INTO PatchJobs (name, job_type, scan_method, target_type, target_value, triggered_by, playbook_id)"
        " VALUES (?,?,?,?,?,?,?)",
        (
            job_name,
            sj["job_type"],
            sj["scan_method"],
            sj["target_type"],
            sj["target_value"],
            actor.username,
            sj["playbook_id"],
        ),
    )
    await db.commit()
    async with db.execute("SELECT last_insert_rowid() AS id") as cur:
        job_id = (await cur.fetchone())["id"]

    for h in hosts:
        await db.execute("INSERT INTO PatchResults (job_id, host_id) VALUES (?,?)", (job_id, h["id"]))
    await db.commit()

    if sj["job_type"] == "cve_check":
        asyncio.create_task(run_cve_job(job_id, hosts, sj["scan_method"]))
    else:
        asyncio.create_task(run_patch_job(job_id, hosts, sj["playbook_id"]))
    return {"id": job_id}
