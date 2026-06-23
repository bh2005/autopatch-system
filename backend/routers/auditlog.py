from aiosqlite import Connection
from fastapi import (
    APIRouter,
    Depends,
)

from database import get_db
from deps import (
    CurrentUser,
    require_admin,
)

router = APIRouter(prefix="/auditlog", tags=["auditlog"])


@router.get("")
async def list_entries(
    limit: int = 200,
    action: str = "",
    user: str = "",
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    conditions: list[str] = []
    args: list = []

    if action:
        conditions.append("action = ?")
        args.append(action)
    if user:
        conditions.append("username LIKE ?")
        args.append(f"%{user}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    args.append(limit)

    async with db.execute(f"SELECT * FROM AuditLog {where} ORDER BY ts DESC LIMIT ?", args) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@router.get("/actions")
async def list_actions(_: CurrentUser = Depends(require_admin), db: Connection = Depends(get_db)):
    """Gibt alle vorkommenden Aktionstypen zurück – für Filter-Dropdown."""
    async with db.execute("SELECT DISTINCT action FROM AuditLog ORDER BY action") as cur:
        rows = await cur.fetchall()
    return [r["action"] for r in rows]
