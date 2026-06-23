from aiosqlite import Connection
from fastapi import (
    APIRouter,
    Depends,
)

from database import get_db
from deps import (
    CurrentUser,
    get_current_user,
)

router = APIRouter(prefix="/reports", tags=["reports"])


async def _permitted_ids(user: CurrentUser, db: Connection) -> list[int] | None:
    if user.role in ("admin", "viewer"):
        return None
    async with db.execute("SELECT host_id FROM UserHostPermissions WHERE user_id=?", (user.id,)) as cur:
        rows = await cur.fetchall()
    return [r["host_id"] for r in rows]


@router.get("/summary")
async def summary(
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    ids = await _permitted_ids(user, db)

    if ids is None:
        base = ""
        args: list = []
    elif ids:
        base = f"WHERE id IN ({','.join('?'*len(ids))})"
        args = ids
    else:
        return {"total_hosts": 0, "ok": 0, "error": 0, "reboot_required": 0, "running_jobs": 0}

    async def count(where):
        async with db.execute(f"SELECT COUNT(*) AS n FROM Hosts {where}", args) as cur:
            return (await cur.fetchone())["n"]

    total = await count(base)
    ok = await count(f"{base} {'AND' if base else 'WHERE'} status='ok'")
    err = await count(f"{base} {'AND' if base else 'WHERE'} status='error'")
    reboot = await count(f"{base} {'AND' if base else 'WHERE'} status='reboot_required'")

    async with db.execute("SELECT COUNT(*) AS n FROM PatchJobs WHERE status='running'") as cur:
        running = (await cur.fetchone())["n"]

    return {"total_hosts": total, "ok": ok, "error": err, "reboot_required": reboot, "running_jobs": running}


@router.get("/history")
async def job_history(
    limit: int = 50,
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    ids = await _permitted_ids(user, db)

    if ids is None:
        async with db.execute(
            """SELECT j.*, COUNT(r.id) AS host_count,
                      SUM(CASE WHEN r.status='success' THEN 1 ELSE 0 END) AS success_count,
                      SUM(CASE WHEN r.status='failed'  THEN 1 ELSE 0 END) AS failed_count
               FROM PatchJobs j LEFT JOIN PatchResults r ON r.job_id = j.id
               GROUP BY j.id ORDER BY j.created_at DESC LIMIT ?""",
            (limit,),
        ) as cur:
            rows = await cur.fetchall()
    elif ids:
        placeholders = ",".join("?" * len(ids))
        async with db.execute(
            f"""SELECT j.*, COUNT(r.id) AS host_count,
                       SUM(CASE WHEN r.status='success' THEN 1 ELSE 0 END) AS success_count,
                       SUM(CASE WHEN r.status='failed'  THEN 1 ELSE 0 END) AS failed_count
                FROM PatchJobs j
                JOIN PatchResults r ON r.job_id = j.id
                WHERE r.host_id IN ({placeholders})
                GROUP BY j.id ORDER BY j.created_at DESC LIMIT ?""",
            [*ids, limit],
        ) as cur:
            rows = await cur.fetchall()
    else:
        rows = []

    return [dict(r) for r in rows]


@router.get("/host/{host_id}")
async def host_report(
    host_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    ids = await _permitted_ids(user, db)
    if ids is not None and host_id not in ids:
        return []

    async with db.execute(
        """SELECT pr.*, j.name AS job_name, j.created_at AS job_created_at
           FROM PatchResults pr JOIN PatchJobs j ON j.id = pr.job_id
           WHERE pr.host_id=? ORDER BY pr.finished_at DESC""",
        (host_id,),
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]
