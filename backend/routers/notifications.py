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

from database import get_db
from deps import (
    CurrentUser,
    require_admin,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])


class NotificationCreate(BaseModel):
    name: str
    type: Literal["email", "webhook"]
    target: str
    on_success: int = 0
    on_failure: int = 1
    on_always: int = 0
    enabled: int = 1


class NotificationUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[Literal["email", "webhook"]] = None
    target: Optional[str] = None
    on_success: Optional[int] = None
    on_failure: Optional[int] = None
    on_always: Optional[int] = None
    enabled: Optional[int] = None


@router.get("")
async def list_notifications(
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT * FROM Notifications ORDER BY name") as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@router.post("", status_code=201)
async def create_notification(
    body: NotificationCreate,
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    await db.execute(
        """INSERT INTO Notifications (name, type, target, on_success, on_failure, on_always, enabled)
           VALUES (?,?,?,?,?,?,?)""",
        (body.name, body.type, body.target, body.on_success, body.on_failure, body.on_always, body.enabled),
    )
    await db.commit()
    async with db.execute("SELECT last_insert_rowid() AS id") as cur:
        row = await cur.fetchone()
    return {"id": row["id"]}


@router.put("/{nid}")
async def update_notification(
    nid: int,
    body: NotificationUpdate,
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    if not fields:
        raise HTTPException(400, "Keine Felder")
    sets = ", ".join(f"{k}=?" for k in fields)
    await db.execute(f"UPDATE Notifications SET {sets} WHERE id=?", (*fields.values(), nid))
    await db.commit()
    return {"ok": True}


@router.delete("/{nid}", status_code=204)
async def delete_notification(
    nid: int,
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    await db.execute("DELETE FROM Notifications WHERE id=?", (nid,))
    await db.commit()


@router.post("/test/{nid}")
async def test_notification(
    nid: int,
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    """Sendet eine Test-Benachrichtigung."""
    async with db.execute("SELECT * FROM Notifications WHERE id=?", (nid,)) as cur:
        n = await cur.fetchone()
    if not n:
        raise HTTPException(404, "Nicht gefunden")

    import asyncio
    import sqlite3

    from database import DB_PATH
    from notifier import (
        _send_email,
        _send_webhook,
    )

    subject = "[AutoPatch] Test-Benachrichtigung"
    body = "Dies ist eine Test-Nachricht vom AutoPatch Manager."

    if n["type"] == "email":
        conn = sqlite3.connect(str(DB_PATH))
        await asyncio.get_event_loop().run_in_executor(None, _send_email, conn, n["target"], subject, body)
        conn.close()
    else:
        await _send_webhook(n["target"], {"type": "test", "message": body})

    return {"ok": True}
