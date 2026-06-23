"""Hintergrund-Task: prüft jede Minute ob ein ScheduledJob fällig ist."""

import asyncio
import sqlite3
from datetime import (
    datetime,
    timezone,
)

from croniter import croniter

from app.logger import get_logger
from cve_runner import run_cve_job
from database import DB_PATH
from patch_runner import run_patch_job

log = get_logger(__name__)


def _db():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(second=0, microsecond=0)


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def calc_next_run(cron_expr: str, base: datetime | None = None) -> str:
    base = base or _now_utc()
    return _iso(croniter(cron_expr, base).get_next(datetime))


def recalculate_all_next_runs():
    """Beim Start: next_run für alle aktiven Scheduled Jobs neu berechnen."""
    conn = _db()
    jobs = conn.execute("SELECT id, cron_expr FROM ScheduledJobs WHERE enabled=1").fetchall()
    for j in jobs:
        conn.execute(
            "UPDATE ScheduledJobs SET next_run=? WHERE id=?",
            (calc_next_run(j["cron_expr"]), j["id"]),
        )
    conn.commit()
    conn.close()


async def scheduler_loop():
    """Läuft als asyncio-Background-Task. Prüft jede Minute fällige Jobs."""
    log.info("scheduler started")
    while True:
        await asyncio.sleep(60)
        try:
            await _tick()
        except Exception:
            log.exception("scheduler error")


async def _tick():
    now = _now_utc()
    conn = _db()
    await _maybe_auto_cve(conn, now)
    due = conn.execute(
        "SELECT * FROM ScheduledJobs WHERE enabled=1 AND next_run <= ?",
        (_iso(now),),
    ).fetchall()

    for sj in due:
        if not _in_window(sj, conn, now):
            log.info("scheduled job skipped outside maintenance window", job_name=sj["name"], job_id=sj["id"])
            _advance(conn, sj, now)
            continue

        hosts = _resolve_hosts(sj, conn)
        if not hosts:
            _advance(conn, sj, now)
            continue

        # PatchJob-Eintrag anlegen
        playbook_id = sj["playbook_id"] if "playbook_id" in sj.keys() else None
        job_type = sj["job_type"] if "job_type" in sj.keys() else "patch"
        scan_method = sj["scan_method"] if "scan_method" in sj.keys() else "osv"
        conn.execute(
            """INSERT INTO PatchJobs (name, job_type, scan_method, target_type, target_value, triggered_by, playbook_id)
               VALUES (?,?,?,?,?,?,?)""",
            (sj["name"], job_type, scan_method, sj["target_type"], sj["target_value"], "scheduler", playbook_id),
        )
        conn.commit()
        job_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        for h in hosts:
            conn.execute(
                "INSERT INTO PatchResults (job_id, host_id) VALUES (?,?)",
                (job_id, h["id"]),
            )
        conn.commit()

        # Nächsten Lauf berechnen und last_run setzen
        _advance(conn, sj, now)

        if job_type == "cve_check":
            asyncio.create_task(run_cve_job(job_id, hosts, scan_method))
        else:
            asyncio.create_task(run_patch_job(job_id, hosts, playbook_id))
        log.info("scheduled job started", job_name=sj["name"], job_id=job_id, job_type=job_type)

    conn.close()


async def _maybe_auto_cve(conn: sqlite3.Connection, now: datetime):
    """Täglicher automatischer CVE-Check für alle Hosts wenn aktiviert."""
    try:
        row = conn.execute("SELECT value FROM Settings WHERE key='cve_alert_enabled'").fetchone()
        if not row or row["value"] != "true":
            return
        last_row = conn.execute("SELECT value FROM Settings WHERE key='cve_alert_last_run'").fetchone()
        last_run_str = last_row["value"] if last_row else ""
        if last_run_str:
            last_run = datetime.fromisoformat(last_run_str.replace("Z", "+00:00"))
            if (now - last_run.replace(tzinfo=timezone.utc)).total_seconds() < 82800:  # 23h
                return
        hosts = conn.execute("SELECT * FROM Hosts WHERE enabled=1").fetchall()
        hosts = [dict(h) for h in hosts]
        if not hosts:
            return
        conn.execute("UPDATE Settings SET value=? WHERE key='cve_alert_last_run'", (_iso(now),))
        conn.commit()
        conn.execute(
            "INSERT INTO PatchJobs (name, job_type, scan_method, target_type, triggered_by) VALUES (?,?,?,?,?)",
            ("Auto-CVE-Alert-Check", "cve_check", "osv", "all", "auto-alert"),
        )
        conn.commit()
        job_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        for h in hosts:
            conn.execute("INSERT INTO PatchResults (job_id, host_id) VALUES (?,?)", (job_id, h["id"]))
        conn.commit()
        asyncio.create_task(run_cve_job(job_id, hosts))
        log.info("auto cve alert check started", job_id=job_id, hosts=len(hosts))
    except Exception as exc:
        log.warning("auto cve alert check failed", error=str(exc))


def _resolve_hosts(sj: sqlite3.Row, conn: sqlite3.Connection) -> list[dict]:
    t, v = sj["target_type"], sj["target_value"]
    if t == "all":
        rows = conn.execute("SELECT * FROM Hosts WHERE enabled=1").fetchall()
    elif t == "group":
        rows = conn.execute("SELECT * FROM Hosts WHERE enabled=1 AND group_name=?", (v,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM Hosts WHERE enabled=1 AND id=?", (v,)).fetchall()
    return [dict(r) for r in rows]


def _in_window(sj: sqlite3.Row, conn: sqlite3.Connection, now: datetime) -> bool:
    """Gibt True zurück wenn kein Wartungsfenster existiert oder das aktuelle zutrifft."""
    windows = conn.execute("SELECT * FROM MaintenanceWindows WHERE enabled=1").fetchall()
    if not windows:
        return True

    weekday = str(now.weekday())  # 0=Montag, 6=Sonntag
    time_str = now.strftime("%H:%M")

    applicable = [
        w
        for w in windows
        if w["target_type"] == "all"
        or (w["target_type"] == sj["target_type"] and w["target_value"] == sj["target_value"])
    ]
    if not applicable:
        return True  # Kein Fenster für diesen Job → immer erlaubt

    for w in applicable:
        days = [d.strip() for d in w["weekdays"].split(",")]
        if weekday in days and w["start_time"] <= time_str <= w["end_time"]:
            return True
    return False


def _advance(conn: sqlite3.Connection, sj: sqlite3.Row, now: datetime):
    conn.execute(
        "UPDATE ScheduledJobs SET last_run=?, next_run=? WHERE id=?",
        (_iso(now), calc_next_run(sj["cron_expr"], now), sj["id"]),
    )
    conn.commit()
