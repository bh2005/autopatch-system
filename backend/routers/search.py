"""Globale Suche — Hosts, Patch-Jobs, Audit-Log."""

from fastapi import (
    APIRouter,
    Depends,
    Query,
)

from database import get_db
from deps import get_current_user

router = APIRouter(prefix="/search", tags=["search"])


@router.get("")
async def search(
    q: str = Query(..., min_length=1, max_length=100),
    _=Depends(get_current_user),
    db=Depends(get_db),
):
    like = f"%{q}%"

    async with db.execute(
        "SELECT id,hostname,ip,os_type,status,group_name FROM Hosts"
        " WHERE hostname LIKE ? OR ip LIKE ? OR group_name LIKE ? LIMIT 8",
        (like, like, like),
    ) as cur:
        hosts = [dict(r) for r in await cur.fetchall()]

    async with db.execute(
        "SELECT id,name,status,created_at FROM PatchJobs" " WHERE name LIKE ? ORDER BY created_at DESC LIMIT 8",
        (like,),
    ) as cur:
        jobs = [dict(r) for r in await cur.fetchall()]

    async with db.execute(
        "SELECT id,ts,username,action,detail FROM AuditLog"
        " WHERE action LIKE ? OR detail LIKE ? OR username LIKE ?"
        " ORDER BY ts DESC LIMIT 8",
        (like, like, like),
    ) as cur:
        logs = [dict(r) for r in await cur.fetchall()]

    return {"hosts": hosts, "jobs": jobs, "logs": logs}
