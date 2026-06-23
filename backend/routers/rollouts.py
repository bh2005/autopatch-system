"""Staged-Rollout-Verwaltung."""

import asyncio
from typing import Optional

from aiosqlite import Connection
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)
from pydantic import BaseModel

from audit import log_action
from database import get_db
from deps import (
    CurrentUser,
    get_current_user,
    require_admin,
)

router = APIRouter(prefix="/rollouts", tags=["rollouts"])


class StageIn(BaseModel):
    name: str
    target_type: str
    target_value: Optional[str] = None
    delay_minutes: int = 0
    require_approval: bool = True


class RolloutIn(BaseModel):
    name: str
    stages: list[StageIn]


@router.get("")
async def list_rollouts(user: CurrentUser = Depends(get_current_user), db: Connection = Depends(get_db)):
    async with db.execute("SELECT * FROM Rollouts ORDER BY created_at DESC LIMIT 50") as cur:
        rollouts = [dict(r) for r in await cur.fetchall()]
    for r in rollouts:
        async with db.execute("SELECT * FROM RolloutStages WHERE rollout_id=? ORDER BY stage_order", (r["id"],)) as cur:
            r["stages"] = [dict(s) for s in await cur.fetchall()]
    return rollouts


@router.get("/{rollout_id}")
async def get_rollout(rollout_id: int, user: CurrentUser = Depends(get_current_user), db: Connection = Depends(get_db)):
    async with db.execute("SELECT * FROM Rollouts WHERE id=?", (rollout_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Rollout nicht gefunden")
    result = dict(row)
    async with db.execute(
        "SELECT rs.*, pj.status AS job_status FROM RolloutStages rs "
        "LEFT JOIN PatchJobs pj ON pj.id=rs.job_id "
        "WHERE rs.rollout_id=? ORDER BY rs.stage_order",
        (rollout_id,),
    ) as cur:
        result["stages"] = [dict(s) for s in await cur.fetchall()]
    return result


@router.post("", status_code=201)
async def create_rollout(
    body: RolloutIn,
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    if not body.stages:
        raise HTTPException(400, "Mindestens eine Stage erforderlich")
    await db.execute("INSERT INTO Rollouts (name, created_by) VALUES (?,?)", (body.name, actor.username))
    await db.commit()
    async with db.execute("SELECT last_insert_rowid() AS id") as cur:
        rollout_id = (await cur.fetchone())["id"]
    for i, stage in enumerate(body.stages):
        await db.execute(
            "INSERT INTO RolloutStages"
            " (rollout_id, stage_order, name, target_type, target_value, delay_minutes, require_approval)"
            " VALUES (?,?,?,?,?,?,?)",
            (
                rollout_id,
                i,
                stage.name,
                stage.target_type,
                stage.target_value,
                stage.delay_minutes,
                1 if stage.require_approval else 0,
            ),
        )
    await db.commit()
    log_action(
        "rollout_create",
        user_id=actor.id,
        username=actor.username,
        resource_type="rollout",
        resource_id=str(rollout_id),
        detail=f"name={body.name} stages={len(body.stages)}",
    )
    return {"id": rollout_id}


@router.post("/{rollout_id}/start", status_code=202)
async def start_rollout(
    rollout_id: int,
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT status FROM Rollouts WHERE id=?", (rollout_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Rollout nicht gefunden")
    if row["status"] not in ("draft",):
        raise HTTPException(409, f"Rollout ist bereits im Status '{row['status']}'")
    from rollout_runner import run_rollout

    asyncio.create_task(run_rollout(rollout_id))
    log_action(
        "rollout_start",
        user_id=actor.id,
        username=actor.username,
        resource_type="rollout",
        resource_id=str(rollout_id),
    )
    return {"ok": True}


@router.post("/{rollout_id}/approve")
async def approve_rollout(
    rollout_id: int,
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT status FROM Rollouts WHERE id=?", (rollout_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Rollout nicht gefunden")
    if row["status"] != "paused":
        raise HTTPException(409, "Rollout wartet nicht auf Freigabe")
    from rollout_runner import approve as _approve

    ok = _approve(rollout_id)
    log_action(
        "rollout_approve",
        user_id=actor.id,
        username=actor.username,
        resource_type="rollout",
        resource_id=str(rollout_id),
    )
    return {"ok": ok}


@router.post("/{rollout_id}/cancel")
async def cancel_rollout(
    rollout_id: int,
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT status FROM Rollouts WHERE id=?", (rollout_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Rollout nicht gefunden")
    if row["status"] in ("draft", "done", "failed", "cancelled"):
        raise HTTPException(
            409,
            f"Rollout kann nicht abgebrochen werden (status={row['status']})"
            " — Draft-Rollouts loeschen statt abbrechen",
        )
    from rollout_runner import _approval_events

    _approval_events.pop(rollout_id, None)
    await db.execute(
        "UPDATE Rollouts SET status='cancelled'," " finished_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?",
        (rollout_id,),
    )
    await db.commit()
    log_action(
        "rollout_cancel",
        user_id=actor.id,
        username=actor.username,
        resource_type="rollout",
        resource_id=str(rollout_id),
    )
    return {"ok": True}


@router.delete("/{rollout_id}", status_code=204)
async def delete_rollout(
    rollout_id: int,
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT status FROM Rollouts WHERE id=?", (rollout_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Rollout nicht gefunden")
    if row["status"] in ("running", "paused"):
        raise HTTPException(409, "Laufende Rollouts können nicht gelöscht werden — zuerst abbrechen")
    await db.execute("DELETE FROM Rollouts WHERE id=?", (rollout_id,))
    await db.commit()
