"""Staged-Rollout-Executor — führt Rollout-Stages sequenziell durch."""

from __future__ import annotations

import asyncio
import sqlite3
from datetime import (
    datetime,
    timezone,
)

from app.logger import get_logger
from broadcast import manager
from database import DB_PATH
from patch_runner import run_patch_job

log = get_logger(__name__)

_approval_events: dict[int, asyncio.Event] = {}


def _db():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def approve(rollout_id: int) -> bool:
    ev = _approval_events.get(rollout_id)
    if ev:
        ev.set()
        return True
    return False


async def _broadcast(rollout_id: int, status: str, stage: int | None = None, msg: str = ""):
    await manager.broadcast(
        {
            "type": "rollout_update",
            "rollout_id": rollout_id,
            "status": status,
            "current_stage": stage,
            "msg": msg,
        }
    )


def _resolve_hosts(target_type: str, target_value: str | None, conn) -> list[dict]:
    if target_type == "all":
        rows = conn.execute("SELECT * FROM Hosts WHERE enabled=1").fetchall()
    elif target_type == "group":
        rows = conn.execute("SELECT * FROM Hosts WHERE enabled=1 AND group_name=?", (target_value,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM Hosts WHERE enabled=1 AND id=?", (target_value,)).fetchall()
    return [dict(r) for r in rows]


async def run_rollout(rollout_id: int):
    conn = _db()
    try:
        conn.execute("UPDATE Rollouts SET status='running', started_at=? WHERE id=?", (_now(), rollout_id))
        conn.commit()

        stages = conn.execute(
            "SELECT * FROM RolloutStages WHERE rollout_id=? ORDER BY stage_order", (rollout_id,)
        ).fetchall()

        for stage in stages:
            conn.execute("UPDATE Rollouts SET current_stage=? WHERE id=?", (stage["stage_order"], rollout_id))
            conn.commit()
            await _broadcast(rollout_id, "running", stage["stage_order"], f"Stage '{stage['name']}' startet…")

            hosts = _resolve_hosts(stage["target_type"], stage["target_value"], conn)
            if not hosts:
                log.warning("rollout stage: no hosts", rollout_id=rollout_id, stage=stage["name"])
                conn.execute("UPDATE RolloutStages SET status='skipped' WHERE id=?", (stage["id"],))
                conn.commit()
                continue

            conn.execute(
                "INSERT INTO PatchJobs"
                " (name, job_type, target_type, target_value, triggered_by)"
                " VALUES (?,?,?,?,?)",
                (
                    f"[Rollout] {stage['name']}",
                    "patch",
                    stage["target_type"],
                    stage["target_value"],
                    f"rollout:{rollout_id}",
                ),
            )
            conn.commit()
            job_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
            for h in hosts:
                conn.execute("INSERT INTO PatchResults (job_id, host_id) VALUES (?,?)", (job_id, h["id"]))
            conn.commit()
            conn.execute("UPDATE RolloutStages SET status='running', job_id=? WHERE id=?", (job_id, stage["id"]))
            conn.commit()
            conn.close()

            await run_patch_job(job_id, hosts)

            conn = _db()
            job_status = conn.execute("SELECT status FROM PatchJobs WHERE id=?", (job_id,)).fetchone()["status"]

            if job_status != "success":
                conn.execute("UPDATE RolloutStages SET status='failed' WHERE id=?", (stage["id"],))
                conn.execute("UPDATE Rollouts SET status='failed', finished_at=? WHERE id=?", (_now(), rollout_id))
                conn.commit()
                msg = f"Stage '{stage['name']}' fehlgeschlagen (Job #{job_id})"
                await _broadcast(rollout_id, "failed", stage["stage_order"], msg)
                return

            conn.execute("UPDATE RolloutStages SET status='done' WHERE id=?", (stage["id"],))
            conn.commit()
            await _broadcast(rollout_id, "running", stage["stage_order"], f"Stage '{stage['name']}' abgeschlossen ✓")

            is_last = stage["stage_order"] == max(s["stage_order"] for s in stages)
            if is_last:
                break

            if stage["delay_minutes"] > 0:
                delay_msg = f"Warte {stage['delay_minutes']} Minuten…"
                await _broadcast(rollout_id, "running", stage["stage_order"], delay_msg)
                await asyncio.sleep(stage["delay_minutes"] * 60)

            if stage["require_approval"]:
                conn.execute("UPDATE Rollouts SET status='paused' WHERE id=?", (rollout_id,))
                conn.commit()
                await _broadcast(rollout_id, "paused", stage["stage_order"], "Warte auf Freigabe für nächste Stage…")

                ev = asyncio.Event()
                _approval_events[rollout_id] = ev
                try:
                    approved = await asyncio.wait_for(ev.wait(), timeout=86400)
                except asyncio.TimeoutError:
                    approved = False
                finally:
                    _approval_events.pop(rollout_id, None)

                if not approved:
                    conn.execute(
                        "UPDATE Rollouts SET status='cancelled', finished_at=? WHERE id=?",
                        (_now(), rollout_id),
                    )
                    conn.commit()
                    await _broadcast(rollout_id, "cancelled", stage["stage_order"], "Timeout — kein Approval erhalten")
                    return

                conn.execute("UPDATE Rollouts SET status='running' WHERE id=?", (rollout_id,))
                conn.commit()

        conn.execute("UPDATE Rollouts SET status='done', finished_at=? WHERE id=?", (_now(), rollout_id))
        conn.commit()
        await _broadcast(rollout_id, "done", None, "Rollout erfolgreich abgeschlossen ✓")
        log.info("rollout done", rollout_id=rollout_id)

    except Exception as exc:
        log.exception("rollout error", rollout_id=rollout_id, error=str(exc))
        try:
            conn.execute("UPDATE Rollouts SET status='failed', finished_at=? WHERE id=?", (_now(), rollout_id))
            conn.commit()
        except Exception:
            pass
        await _broadcast(rollout_id, "failed", None, f"Fehler: {exc}")
    finally:
        try:
            conn.close()
        except Exception:
            pass
