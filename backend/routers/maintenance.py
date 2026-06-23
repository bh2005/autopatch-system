"""Wartungsfenster — definiert, wann der Scheduler Patch-Jobs ausführen darf."""

from typing import (
    Literal,
    Optional,
)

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

router = APIRouter(prefix="/maintenance", tags=["maintenance"])


class WindowIn(BaseModel):
    name: str
    target_type: Literal["host", "group", "all"]
    target_value: Optional[str] = None
    weekdays: str = "0,1,2,3,4,5,6"
    start_time: str = "02:00"
    end_time: str = "04:00"
    enabled: int = 1


class WindowPatch(BaseModel):
    name: Optional[str] = None
    target_type: Optional[Literal["host", "group", "all"]] = None
    target_value: Optional[str] = None
    weekdays: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    enabled: Optional[int] = None


@router.get("")
async def list_all(db=Depends(get_db), _=Depends(require_admin)):
    async with db.execute("SELECT * FROM MaintenanceWindows ORDER BY name") as cur:
        return [dict(r) for r in await cur.fetchall()]


@router.post("", status_code=201)
async def create(body: WindowIn, actor: CurrentUser = Depends(require_admin), db=Depends(get_db)):
    await db.execute(
        """INSERT INTO MaintenanceWindows
           (name,target_type,target_value,weekdays,start_time,end_time,enabled,created_by)
           VALUES (?,?,?,?,?,?,?,?)""",
        (
            body.name,
            body.target_type,
            body.target_value,
            body.weekdays,
            body.start_time,
            body.end_time,
            body.enabled,
            actor.id,
        ),
    )
    await db.commit()
    async with db.execute("SELECT last_insert_rowid() AS id") as cur:
        return {"id": (await cur.fetchone())["id"]}


@router.put("/{win_id}")
async def update(win_id: int, body: WindowPatch, _=Depends(require_admin), db=Depends(get_db)):
    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    if not fields:
        raise HTTPException(400, "Keine Felder angegeben")
    sets = ", ".join(f"{k}=?" for k in fields)
    await db.execute(f"UPDATE MaintenanceWindows SET {sets} WHERE id=?", (*fields.values(), win_id))
    await db.commit()
    return {"ok": True}


@router.delete("/{win_id}", status_code=204)
async def delete(win_id: int, _=Depends(require_admin), db=Depends(get_db)):
    await db.execute("DELETE FROM MaintenanceWindows WHERE id=?", (win_id,))
    await db.commit()
