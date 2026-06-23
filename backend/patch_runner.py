"""Führt Ansible-Patch-Playbooks aus und streamt Logs per WebSocket.

Wird von routers/jobs.py (manuelle Jobs) und scheduler.py (geplante Jobs) genutzt.
"""

from __future__ import annotations

import asyncio
import json
import os
import pathlib
import re
import sqlite3
import tempfile
from datetime import (
    datetime,
    timezone,
)

from app.logger import get_logger
from broadcast import manager
from database import DB_PATH
from inventory_export import generate_inventory

_PLAYBOOK_DIR = pathlib.Path(os.environ.get("ANSIBLE_DIR", "/app/ansible")) / "playbooks"
_INVENTORY = os.environ.get("ANSIBLE_INVENTORY", "/app/ansible/inventory/hosts.yml")

# Semaphore: begrenzt gleichzeitig laufende ansible-playbook Prozesse.
# Wird beim ersten Job aus Settings gelesen und dann eingefroren.
_semaphore: asyncio.Semaphore | None = None


def _get_semaphore() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        conn = _db()
        n = int(_setting(conn, "max_parallel_hosts") or "5")
        conn.close()
        _semaphore = asyncio.Semaphore(max(1, n))
    return _semaphore


def reset_semaphore():
    """Wird aufgerufen wenn max_parallel_hosts in Settings geändert wird."""
    global _semaphore
    _semaphore = None


PLAYBOOKS = {
    "debian": _PLAYBOOK_DIR / "patch_debian_ubuntu.yml",
    "ubuntu": _PLAYBOOK_DIR / "patch_debian_ubuntu.yml",
    "suse": _PLAYBOOK_DIR / "patch_suse.yml",
}

DRYRUN_PLAYBOOK = _PLAYBOOK_DIR / "gather_updates.yml"

_running: set[int] = set()
_processes: dict[int, asyncio.subprocess.Process] = {}

log = get_logger(__name__)

# Marker that Ansible roles write to stdout for structured result pickup
_RESULT_MARKER = "AUTOPATCH_JSON"
_DIFF_MARKER   = "AUTOPATCH_DIFF"
_LYNIS_MARKER  = "LYNIS_JSON"

# Regex patterns to extract data from ansible-playbook stdout
_RE_PACKAGES = re.compile(r"(\d+)\s+upgraded")
_RE_REBOOT = re.compile(r'"reboot_required"\s*:\s*(true|false)', re.I)


def _refresh_inventory(conn: sqlite3.Connection) -> None:
    """Re-generate hosts.yml from DB before every Ansible run."""
    inv_path = _setting(conn, "ansible_inventory") or _INVENTORY
    try:
        n = generate_inventory(inv_path)
        log.info("inventory refreshed", path=inv_path, hosts=n)
    except Exception as exc:
        log.warning("inventory refresh failed", error=str(exc))


def _ansible_json(line: str, marker: str) -> dict:
    """Extract JSON that follows `marker` in an Ansible debug stdout line.

    Ansible's callback JSON-encodes the msg value, so the fragment after the marker
    is the unquoted content of a JSON string (quotes escaped as \\", newlines as \\\\n).
    We try a direct parse first; on failure we strip the outer string encoding.
    """
    idx = line.index(marker) + len(marker)
    fragment = line[idx:].strip()
    try:
        return json.loads(fragment)
    except json.JSONDecodeError:
        # Ansible wraps the msg in a JSON string → decode one layer, then parse inner JSON
        inner = json.loads('"' + fragment.rstrip('"') + '"')
        return json.loads(inner)


def _parse_results(log_text: str) -> dict[str, dict]:
    results: dict[str, dict] = {}
    for line in log_text.splitlines():
        if _RESULT_MARKER not in line:
            continue
        try:
            data = _ansible_json(line, _RESULT_MARKER)
            host = data.get("host", "")
            if host:
                results[host] = {
                    "packages_updated": int(data.get("packages_updated", 0)),
                    "reboot_required": bool(data.get("reboot_required", False)),
                    "skip_reason": data.get("skip_reason"),
                }
        except Exception:
            pass
    return results


def _parse_pkg_list(raw: str) -> dict[str, str]:
    pkgs: dict[str, str] = {}
    for line in raw.splitlines():
        parts = line.strip().split(" ", 1)
        if len(parts) == 2:
            pkgs[parts[0].split(":")[0]] = parts[1]
    return pkgs


def _compute_diff(before_raw: str, after_raw: str) -> list[dict]:
    before = _parse_pkg_list(before_raw)
    after = _parse_pkg_list(after_raw)
    diff: list[dict] = []
    for pkg, ver_after in after.items():
        ver_before = before.get(pkg)
        if ver_before is None:
            diff.append({"pkg": pkg, "action": "added", "from": None, "to": ver_after})
        elif ver_before != ver_after:
            diff.append({"pkg": pkg, "action": "upgraded", "from": ver_before, "to": ver_after})
    for pkg, ver_before in before.items():
        if pkg not in after:
            diff.append({"pkg": pkg, "action": "removed", "from": ver_before, "to": None})
    return sorted(diff, key=lambda d: (d["action"], d["pkg"]))


def _parse_snapshots(log_text: str) -> dict[str, dict]:
    result: dict[str, dict] = {}
    for line in log_text.splitlines():
        if _DIFF_MARKER not in line:
            continue
        try:
            data = _ansible_json(line, _DIFF_MARKER)
            host = data.get("host", "")
            if host and "after" in data:
                result[host] = _parse_pkg_list(data["after"])
        except Exception:
            pass
    return result


def _parse_lynis(log_text: str) -> dict[str, dict]:
    """Parst LYNIS_JSON Marker → {hostname: {score, warnings, suggestions, version, details_json}}."""
    result: dict[str, dict] = {}
    for line in log_text.splitlines():
        if _LYNIS_MARKER not in line:
            continue
        try:
            data = _ansible_json(line, _LYNIS_MARKER)
            host = data.get("host", "")
            if host:
                details = {
                    "warnings":    data.get("warnings_detail", []),
                    "suggestions": data.get("suggestions_detail", []),
                }
                result[host] = {
                    "score":        int(data.get("score", 0)),
                    "warnings":     int(data.get("warnings", 0)),
                    "suggestions":  int(data.get("suggestions", 0)),
                    "version":      str(data.get("version", "")),
                    "details_json": json.dumps(details),
                }
        except Exception:
            pass
    return result


def _parse_diffs(log_text: str) -> dict[str, list[dict]]:
    result: dict[str, list[dict]] = {}
    for line in log_text.splitlines():
        if _DIFF_MARKER not in line:
            continue
        try:
            data = _ansible_json(line, _DIFF_MARKER)
            host = data.get("host", "")
            if host and "before" in data and "after" in data:
                result[host] = _compute_diff(data["before"], data["after"])
        except Exception:
            pass
    return result


def running_job_ids() -> list[int]:
    return list(_running)


async def cancel_job(job_id: int) -> bool:
    """Bricht einen laufenden Job ab. Gibt True zurück wenn der Prozess gefunden und beendet wurde."""
    proc = _processes.get(job_id)
    if proc is None:
        return False
    try:
        proc.kill()
    except ProcessLookupError:
        pass
    conn = _db()
    conn.execute(
        "UPDATE PatchJobs SET status='failed', finished_at=? WHERE id=? AND status IN ('running','pending')",
        (_now(), job_id),
    )
    conn.execute(
        "UPDATE PatchResults SET status='failed' WHERE job_id=? AND status='running'",
        (job_id,),
    )
    conn.commit()
    conn.close()
    _running.discard(job_id)
    _processes.pop(job_id, None)
    await manager.broadcast({"type": "job_update", "job_id": job_id, "status": "failed"})
    return True


def _db():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _setting(conn: sqlite3.Connection, key: str) -> str:
    row = conn.execute("SELECT value FROM Settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else ""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


async def run_patch_job(job_id: int, hosts: list[dict], playbook_id: int | None = None) -> str:
    """Patcht die übergebenen Hosts und gibt den Gesamtstatus zurück.

    Wenn playbook_id gesetzt ist, wird das Custom-Playbook aus der DB für alle Hosts genutzt.
    Andernfalls greift die OS-basierte Zuordnung (PLAYBOOKS-Dict).
    """
    _running.add(job_id)
    log.info("start run_patch_job", job_id=job_id, hosts=len(hosts), playbook_id=playbook_id)
    conn = _db()
    _refresh_inventory(conn)
    conn.execute("UPDATE PatchJobs SET status='running', started_at=? WHERE id=?", (_now(), job_id))
    conn.commit()
    await manager.broadcast({"type": "job_update", "job_id": job_id, "status": "running"})

    overall = "success"

    if playbook_id is not None:
        row = conn.execute("SELECT name, content FROM Playbooks WHERE id=?", (playbook_id,)).fetchone()
        if not row:
            log.warning("custom playbook not found", job_id=job_id, playbook_id=playbook_id)
            await manager.broadcast(
                {"type": "job_log", "job_id": job_id, "line": f"[ERROR] Playbook ID {playbook_id} nicht gefunden\n"}
            )
            overall = "failed"
        else:
            tmp_path = None
            try:
                with tempfile.NamedTemporaryFile(suffix=".yml", delete=False, mode="w", encoding="utf-8") as f:
                    f.write(row["content"])
                    tmp_path = pathlib.Path(f.name)
                log.info("using custom playbook", job_id=job_id, playbook_name=row["name"], tmp=str(tmp_path))
                await manager.broadcast(
                    {"type": "job_log", "job_id": job_id, "line": f"[INFO] Playbook: {row['name']}\n"}
                )
                overall = await _run_playbook(job_id, hosts, tmp_path, conn)
            finally:
                if tmp_path and tmp_path.exists():
                    tmp_path.unlink(missing_ok=True)
    else:
        os_groups: dict[str, list[dict]] = {}
        for h in hosts:
            os_groups.setdefault(h["os_type"], []).append(h)

        for os_type, group in os_groups.items():
            status = await _run_playbook(job_id, group, PLAYBOOKS.get(os_type), conn)
            if status == "failed":
                overall = "failed"

    conn.execute("UPDATE PatchJobs SET status=?, finished_at=? WHERE id=?", (overall, _now(), job_id))
    conn.commit()
    conn.close()
    _running.discard(job_id)
    log.info("finished run_patch_job", job_id=job_id, status=overall)
    await manager.broadcast({"type": "job_update", "job_id": job_id, "status": overall})

    # Benachrichtigungen auslösen (lazy import vermeidet Circular)
    try:
        from notifier import notify_job_finished

        await notify_job_finished(job_id, overall)
    except Exception:
        pass

    # CVE-Check automatisch nach dem Patchen starten
    try:
        from cve_runner import run_cve_job

        conn2 = _db()
        cve_hosts = [
            dict(r)
            for r in conn2.execute(
                "SELECT * FROM Hosts WHERE id IN ({})".format(",".join(str(h["id"]) for h in hosts))
            ).fetchall()
        ]
        conn2.execute(
            """INSERT INTO PatchJobs (name, job_type, target_type, target_value, triggered_by)
               VALUES (?, 'cve_check', 'host', NULL, 'auto-post-patch')""",
            (f"Auto-CVE nach Job #{job_id}",),
        )
        conn2.commit()
        cve_job_id = conn2.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        for h in cve_hosts:
            conn2.execute("INSERT INTO PatchResults (job_id, host_id) VALUES (?,?)", (cve_job_id, h["id"]))
        conn2.commit()
        conn2.close()
        asyncio.create_task(run_cve_job(cve_job_id, cve_hosts))
        log.info("auto cve_job scheduled after patch", patch_job_id=job_id, cve_job_id=cve_job_id)
    except Exception as exc:
        log.warning("auto cve_job failed to schedule", error=str(exc))

    return overall


async def run_dryrun(ws_job_id: str, hosts: list[dict]):
    """Dry-Run: gather_updates.yml ausführen – kein DB-Job, nur WebSocket-Stream."""
    if not DRYRUN_PLAYBOOK.exists():
        await manager.broadcast(
            {
                "type": "dryrun_log",
                "run_id": ws_job_id,
                "line": "Fehler: gather_updates.yml nicht gefunden\n",
            }
        )
        return

    limit = ",".join(h["hostname"] for h in hosts)
    conn = _db()
    _refresh_inventory(conn)
    ssh_key = _setting(conn, "ansible_ssh_key")
    inv = _setting(conn, "ansible_inventory") or _INVENTORY
    conn.close()

    cmd = ["ansible-playbook", str(DRYRUN_PLAYBOOK), "-i", inv, "--limit", limit]
    if ssh_key and pathlib.Path(ssh_key).exists():
        cmd += ["--private-key", ssh_key]

    log.info("start dryrun", run_id=ws_job_id, hosts=len(hosts))
    await manager.broadcast({"type": "dryrun_start", "run_id": ws_job_id})
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        stdin=asyncio.subprocess.DEVNULL,
        env={
            **os.environ,
            "ANSIBLE_FORCE_COLOR": "0",
            "ANSIBLE_CONFIG": "/app/ansible/ansible.cfg",
            "ANSIBLE_TIMEOUT": "30",
            "DEBIAN_FRONTEND": "noninteractive",
        },
    )
    async for raw in proc.stdout:
        await manager.broadcast(
            {
                "type": "dryrun_log",
                "run_id": ws_job_id,
                "line": raw.decode(errors="replace"),
            }
        )
    await proc.wait()
    log.info("dryrun finished", run_id=ws_job_id, rc=proc.returncode)
    await manager.broadcast(
        {
            "type": "dryrun_done",
            "run_id": ws_job_id,
            "rc": proc.returncode,
        }
    )


async def _run_playbook(
    job_id: int,
    hosts: list[dict],
    playbook: pathlib.Path | None,
    conn: sqlite3.Connection,
) -> str:
    if not playbook or not playbook.exists():
        for h in hosts:
            conn.execute(
                "UPDATE PatchResults SET status='skipped' WHERE job_id=? AND host_id=?",
                (job_id, h["id"]),
            )
        conn.commit()
        log.warning("skip playbook: none for os_type", job_id=job_id, os_type=hosts[0]["os_type"])
        await manager.broadcast(
            {
                "type": "job_log",
                "job_id": job_id,
                "line": f"[SKIP] Kein Playbook für {hosts[0]['os_type']}\n",
            }
        )
        return "success"

    limit = ",".join(h["hostname"] for h in hosts)
    ssh_key = _setting(conn, "ansible_ssh_key")
    inv = _setting(conn, "ansible_inventory") or _INVENTORY
    cmd = ["ansible-playbook", str(playbook), "-i", inv, "--limit", limit]
    if ssh_key and pathlib.Path(ssh_key).exists():
        cmd += ["--private-key", ssh_key]
    if _setting(conn, "proxy_enabled") == "true":
        proxy_env = {
            k: v
            for k, v in {
                "http_proxy": _setting(conn, "proxy_http"),
                "https_proxy": _setting(conn, "proxy_https"),
                "no_proxy": _setting(conn, "proxy_no_proxy"),
            }.items()
            if v
        }
        if proxy_env:
            cmd += ["--extra-vars", json.dumps({"proxy_env": proxy_env})]

    for h in hosts:
        conn.execute(
            "UPDATE PatchResults SET status='running' WHERE job_id=? AND host_id=?",
            (job_id, h["id"]),
        )
    conn.commit()

    sem = _get_semaphore()
    await manager.broadcast(
        {
            "type": "job_log",
            "job_id": job_id,
            "line": f"[QUEUE] Warte auf freien Slot (max {sem._value} parallel)…\n",
        }
    )
    log.info("queued playbook", job_id=job_id, slots=sem._value)

    t0 = asyncio.get_event_loop().time()
    log_buf: list[str] = []

    _MAX_RUNTIME = 7200  # 2 h hard limit per playbook run

    async with sem:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            stdin=asyncio.subprocess.DEVNULL,
            limit=10 * 1024 * 1024,  # 10 MB – AUTOPATCH_DIFF kann sehr lange Zeilen erzeugen
            env={
                **os.environ,
                "ANSIBLE_FORCE_COLOR": "0",
                "ANSIBLE_CONFIG": "/app/ansible/ansible.cfg",
                "ANSIBLE_TIMEOUT": "30",
                "DEBIAN_FRONTEND": "noninteractive",
            },
        )
        _processes[job_id] = proc
        try:
            async with asyncio.timeout(_MAX_RUNTIME):
                async for raw in proc.stdout:
                    line = raw.decode(errors="replace")
                    log_buf.append(line)
                    await manager.broadcast({"type": "job_log", "job_id": job_id, "line": line})
                await proc.wait()
        except TimeoutError:
            log.error("playbook timeout", job_id=job_id, timeout_s=_MAX_RUNTIME)
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            log_buf.append(f"\n[TIMEOUT] Ansible-Prozess nach {_MAX_RUNTIME}s abgebrochen.\n")
        finally:
            _processes.pop(job_id, None)

    duration = round(asyncio.get_event_loop().time() - t0, 1)
    full_log = "".join(log_buf)
    # Ansible exit codes: 0=ok, 2=task failures, 4=unreachable hosts, 6=both
    # rc=4 (only unreachable, no task failures) → partial, not failed
    if proc.returncode == 0:
        status = "success"
    elif proc.returncode == 4:
        status = "partial"
    else:
        status = "failed"
    fin = _now()
    parsed = _parse_results(full_log)
    diffs = _parse_diffs(full_log)
    snapshots = _parse_snapshots(full_log)
    lynis = _parse_lynis(full_log)

    log.info("playbook finished", job_id=job_id, rc=proc.returncode, duration_s=duration)

    # PatchResults.status only allows: pending/running/success/failed/skipped
    # "partial" is a job-level concept — reachable hosts that ran ok get "success"
    host_run_status = "success" if status in ("success", "partial") else "failed"

    for h in hosts:
        r = parsed.get(h["hostname"], {})
        diff = diffs.get(h["hostname"])
        skip_reason = r.get("skip_reason")
        host_status_override = "skipped" if skip_reason else None
        conn.execute(
            """UPDATE PatchResults
               SET status=?, duration_s=?, ansible_log=?, finished_at=?,
                   packages_updated=?, reboot_required=?, packages_diff=?, error_msg=?
               WHERE job_id=? AND host_id=?""",
            (
                host_status_override or host_run_status,
                duration,
                full_log,
                fin,
                r.get("packages_updated", 0),
                1 if r.get("reboot_required") else 0,
                json.dumps(diff) if diff else None,
                skip_reason,
                job_id,
                h["id"],
            ),
        )
        if skip_reason:
            conn.execute("UPDATE Hosts SET last_seen=? WHERE id=?", (fin, h["id"]))
        else:
            _status_map = {"success": "ok", "failed": "error", "partial": "ok"}
            db_status = _status_map.get(status, status)
            host_status = "reboot_required" if r.get("reboot_required") else db_status
            conn.execute(
                "UPDATE Hosts SET status=?, last_seen=? WHERE id=?",
                (host_status, fin, h["id"]),
            )
        snap = snapshots.get(h["hostname"])
        if snap:
            conn.execute(
                "INSERT INTO HostPackageSnapshots (host_id, job_id, packages, recorded_at) VALUES (?,?,?,?)",
                (h["id"], job_id, json.dumps(snap), fin),
            )
        lyr = lynis.get(h["hostname"])
        if lyr:
            conn.execute(
                """INSERT INTO LynisResults
                   (host_id, job_id, hardening_index, warnings, suggestions, lynis_version, details_json, checked_at)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (h["id"], job_id, lyr["score"], lyr["warnings"], lyr["suggestions"],
                 lyr["version"], lyr["details_json"], fin),
            )
            log.info("lynis result saved", host=h["hostname"], score=lyr["score"])
    conn.commit()
    return status
