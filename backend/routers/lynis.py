import json as _json

from aiosqlite import Connection
from fastapi import APIRouter, Depends

from database import get_db
from deps import CurrentUser, get_current_user

router = APIRouter(prefix="/lynis", tags=["lynis"])


@router.get("/summary")
async def lynis_summary(
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    """Letzter Lynis-Score pro Host."""
    async with db.execute(
        """SELECT h.id, h.hostname, h.ip, h.group_name AS 'group',
                  lr.hardening_index, lr.warnings, lr.suggestions,
                  lr.lynis_version, lr.checked_at, lr.job_id
           FROM Hosts h
           LEFT JOIN LynisResults lr ON lr.id = (
               SELECT id FROM LynisResults
               WHERE host_id = h.id
               ORDER BY checked_at DESC LIMIT 1
           )
           ORDER BY h.hostname"""
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@router.get("/host/{host_id}")
async def lynis_host_history(
    host_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    """Lynis-Verlauf (letzte 12 Audits) für einen Host, inkl. Warnungs-Details."""
    async with db.execute(
        """SELECT lr.id, lr.hardening_index, lr.warnings, lr.suggestions,
                  lr.lynis_version, lr.checked_at, lr.job_id, lr.details_json
           FROM LynisResults lr
           WHERE lr.host_id = ?
           ORDER BY lr.checked_at DESC LIMIT 12""",
        (host_id,),
    ) as cur:
        rows = await cur.fetchall()
    result = []
    for r in rows:
        row = dict(r)
        raw = row.pop("details_json", None)
        row["details"] = _json.loads(raw) if raw else {"warnings": [], "suggestions": []}
        result.append(row)
    return result
