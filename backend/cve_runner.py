"""Batch-CVE-Check via OSV.dev — wird von Jobs und Scheduler gestartet."""

from __future__ import annotations

import asyncio
import json
import math
import pathlib
import sqlite3
from datetime import (
    datetime,
    timezone,
)

import asyncssh
import httpx

from app.logger import get_logger
from broadcast import manager
from database import DB_PATH

log = get_logger(__name__)

_running_cve: set[int] = set()

OSV_BATCH_URL = "https://api.osv.dev/v1/querybatch"
OSV_CHUNK_SIZE = 1000

_DEBIAN_ECOSYSTEM = {
    "10": "Debian:10",
    "11": "Debian:11",
    "12": "Debian:12",
    "13": "Debian:13",
    "buster": "Debian:10",
    "bullseye": "Debian:11",
    "bookworm": "Debian:12",
    "trixie": "Debian:13",
}
_UBUNTU_ECOSYSTEM = {
    "18.04": "Ubuntu:18.04 LTS",
    "20.04": "Ubuntu:20.04 LTS",
    "22.04": "Ubuntu:22.04 LTS",
    "24.04": "Ubuntu:24.04 LTS",
}


def _db():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ecosystem(os_type: str, version_id: str) -> str:
    v = version_id.strip().lower()
    if os_type == "debian":
        return _DEBIAN_ECOSYSTEM.get(v, f"Debian:{v}" if v else "")
    if os_type == "ubuntu":
        return _UBUNTU_ECOSYSTEM.get(v, f"Ubuntu:{v} LTS" if v else "")
    return ""


def _cvss3_score(vector: str) -> float | None:
    if not isinstance(vector, str) or not vector.startswith("CVSS:3"):
        return None
    try:
        m: dict[str, str] = {}
        for part in vector.split("/")[1:]:
            if ":" in part:
                k, v = part.split(":", 1)
                m[k] = v
        AV = {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.20}
        AC = {"L": 0.77, "H": 0.44}
        UI = {"N": 0.85, "R": 0.62}
        CIA = {"H": 0.56, "L": 0.22, "N": 0.00}
        s = m.get("S", "U")
        PR = {"N": 0.85, "L": 0.68 if s == "C" else 0.62, "H": 0.50 if s == "C" else 0.27}
        av = AV.get(m.get("AV", ""), 0)
        ac = AC.get(m.get("AC", ""), 0)
        pr = PR.get(m.get("PR", ""), 0)
        ui = UI.get(m.get("UI", ""), 0)
        ci = CIA.get(m.get("C", ""), 0)
        ii = CIA.get(m.get("I", ""), 0)
        ai = CIA.get(m.get("A", ""), 0)
        isc_base = 1 - (1 - ci) * (1 - ii) * (1 - ai)
        isc = 6.42 * isc_base if s == "U" else 7.52 * (isc_base - 0.029) - 3.25 * pow(isc_base - 0.02, 15)
        if isc <= 0:
            return 0.0
        exp = 8.22 * av * ac * pr * ui
        raw = min(isc + exp, 10) if s == "U" else min(1.08 * (isc + exp), 10)
        return math.ceil(raw * 10) / 10
    except Exception:
        return None


def _severity(vuln: dict) -> str:
    _urgency_map = {"CRITICAL": "CRITICAL", "HIGH": "HIGH", "MEDIUM": "MEDIUM", "LOW": "LOW", "UNIMPORTANT": "LOW"}
    for sev in vuln.get("severity", []):
        score_raw = sev.get("score", "")
        score: float | None = None
        try:
            score = float(score_raw)
        except (ValueError, TypeError):
            pass
        if score is None:
            score = _cvss3_score(score_raw)
        if score is not None:
            if score >= 9.0:
                return "CRITICAL"
            if score >= 7.0:
                return "HIGH"
            if score >= 4.0:
                return "MEDIUM"
            if score > 0:
                return "LOW"
    for spec_key in ("database_specific", "ecosystem_specific"):
        spec = vuln.get(spec_key) or {}
        raw = (spec.get("severity") or spec.get("ubuntu_priority") or spec.get("urgency") or "").upper()
        if raw in _urgency_map:
            return _urgency_map[raw]
    for affected in vuln.get("affected", []):
        for spec_key in ("ecosystem_specific", "database_specific"):
            spec = affected.get(spec_key) or {}
            raw = (spec.get("urgency") or spec.get("severity") or "").upper()
            if raw in _urgency_map:
                return _urgency_map[raw]
    return "UNKNOWN"


def _store_result(host_id: int, ecosystem: str, pkg_count: int, findings: list, conn: sqlite3.Connection):
    counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for f in findings:
        k = f["severity"].upper()
        if k in counts:
            counts[k] += 1
    conn.execute(
        "INSERT INTO CVEChecks"
        " (host_id, ecosystem, total_packages, critical_count, high_count,"
        "  medium_count, low_count, results_json, checked_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            host_id,
            ecosystem,
            pkg_count,
            counts["CRITICAL"],
            counts["HIGH"],
            counts["MEDIUM"],
            counts["LOW"],
            json.dumps(findings),
            _now(),
        ),
    )
    conn.commit()


async def _ssh_run(ssh, cmd: str) -> str:
    try:
        r = await ssh.run(cmd, check=False)
        return (r.stdout or "").strip()
    except Exception:
        return ""


async def _check_one_host(host: dict, ssh_key: str, conn: sqlite3.Connection) -> str:
    """CVE-Check für einen einzelnen Host. Gibt 'success' oder 'failed' zurück."""
    client_keys = [ssh_key] if ssh_key and pathlib.Path(ssh_key).exists() else []
    try:
        async with asyncssh.connect(
            host["ip"],
            port=int(host["ssh_port"]),
            username=host["ssh_user"],
            client_keys=client_keys,
            known_hosts=None,
            connect_timeout=15,
        ) as ssh:
            version_id = await _ssh_run(ssh, "grep '^VERSION_ID' /etc/os-release | cut -d= -f2 | tr -d '\"'")
            os_type = host["os_type"]
            eco = _ecosystem(os_type, version_id)
            if os_type in ("debian", "ubuntu"):
                pkg_raw = await _ssh_run(ssh, "dpkg-query -W -f='${Package} ${Version}\\n' 2>/dev/null")
            else:
                pkg_raw = await _ssh_run(ssh, r"rpm -qa --queryformat '%{NAME} %{VERSION}-%{RELEASE}\n' 2>/dev/null")
    except Exception as exc:
        log.warning("cve_job ssh failed", host=host["hostname"], error=str(exc))
        return "failed"

    packages: dict[str, str] = {}
    for line in pkg_raw.splitlines():
        parts = line.split(" ", 1)
        if len(parts) == 2:
            name = parts[0].strip().split(":")[0]
            packages[name] = parts[1].strip()

    if not packages or not eco:
        _store_result(host["id"], eco or "unsupported", len(packages), [], conn)
        return "success"

    pkg_list = list(packages.items())
    chunks = [pkg_list[i : i + OSV_CHUNK_SIZE] for i in range(0, len(pkg_list), OSV_CHUNK_SIZE)]
    pkg_vuln_ids: list[list[str]] = [[] for _ in pkg_list]

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            for c_start, chunk in enumerate(chunks):
                queries = [{"version": ver, "package": {"name": name, "ecosystem": eco}} for name, ver in chunk]
                resp = await client.post(OSV_BATCH_URL, json={"queries": queries})
                resp.raise_for_status()
                for i, result in enumerate(resp.json().get("results", [])):
                    pkg_vuln_ids[c_start * OSV_CHUNK_SIZE + i] = [v["id"] for v in result.get("vulns", []) if "id" in v]
    except Exception as exc:
        log.warning("cve_job osv_phase1 failed", host=host["hostname"], error=str(exc))
        return "failed"

    unique_ids = {vid for ids in pkg_vuln_ids for vid in ids}
    vuln_cache: dict[str, dict] = {}
    if unique_ids:
        sem = asyncio.Semaphore(30)

        async def _fetch(client: httpx.AsyncClient, vid: str) -> None:
            async with sem:
                try:
                    r = await client.get(f"https://api.osv.dev/v1/vulns/{vid}")
                    r.raise_for_status()
                    vuln_cache[vid] = r.json()
                except Exception:
                    vuln_cache[vid] = {"id": vid}

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                await asyncio.gather(*[_fetch(client, vid) for vid in unique_ids])
        except Exception as exc:
            log.warning("cve_job osv_phase2 failed", host=host["hostname"], error=str(exc))
            return "failed"

    findings: list[dict] = []
    for pkg_idx, vuln_ids in enumerate(pkg_vuln_ids):
        pkg_name, pkg_ver = pkg_list[pkg_idx]
        for vid in vuln_ids:
            vuln = vuln_cache.get(vid, {"id": vid})
            aliases = [a for a in vuln.get("aliases", []) if a.startswith("CVE-")]
            cve_id = aliases[0] if aliases else vid
            summary = vuln.get("summary") or vuln.get("details", "")
            if len(summary) > 160:
                summary = summary[:157] + "…"
            findings.append(
                {
                    "cve_id": cve_id,
                    "osv_id": vid,
                    "package": pkg_name,
                    "version": pkg_ver,
                    "severity": _severity(vuln),
                    "summary": summary,
                }
            )

    _order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    findings.sort(key=lambda f: _order.get(f["severity"], 9))
    _store_result(host["id"], eco, len(packages), findings, conn)
    await _maybe_alert(host["hostname"], findings, conn)
    return "success"


async def _check_one_host_trivy(host: dict, ssh_key: str, conn: sqlite3.Connection) -> str:
    """Trivy-CVE-Check für einen einzelnen Host. Gibt 'success' oder 'failed' zurück."""
    client_keys = [ssh_key] if ssh_key and pathlib.Path(ssh_key).exists() else []
    try:
        async with asyncssh.connect(
            host["ip"],
            port=int(host["ssh_port"]),
            username=host["ssh_user"],
            client_keys=client_keys,
            known_hosts=None,
            connect_timeout=15,
        ) as ssh:
            which = await _ssh_run(ssh, "which trivy 2>/dev/null || command -v trivy 2>/dev/null")
            if not which:
                log.warning("trivy not installed", host=host["hostname"])
                return "failed"
            try:
                proc = await asyncio.wait_for(
                    ssh.run(
                        "trivy rootfs --scanners vuln --vuln-type os --format json --quiet --timeout 5m /",
                        check=False,
                    ),
                    timeout=360,
                )
                raw = (proc.stdout or "").strip()
            except asyncio.TimeoutError:
                log.warning("trivy timeout", host=host["hostname"])
                return "failed"
    except Exception as exc:
        log.warning("trivy_job ssh failed", host=host["hostname"], error=str(exc))
        return "failed"

    try:
        trivy_data = json.loads(raw)
    except Exception:
        log.warning("trivy json parse error", host=host["hostname"])
        return "failed"

    findings: list[dict] = []
    pkg_names: set[str] = set()
    for result_entry in trivy_data.get("Results", []):
        for vuln in result_entry.get("Vulnerabilities") or []:
            sev = vuln.get("Severity", "UNKNOWN").upper()
            if sev not in ("CRITICAL", "HIGH", "MEDIUM", "LOW"):
                sev = "UNKNOWN"
            pkg = vuln.get("PkgName", "")
            pkg_names.add(pkg)
            summary = vuln.get("Title") or vuln.get("Description") or ""
            if len(summary) > 160:
                summary = summary[:157] + "…"
            findings.append(
                {
                    "cve_id": vuln.get("VulnerabilityID", ""),
                    "osv_id": vuln.get("VulnerabilityID", ""),
                    "package": pkg,
                    "version": vuln.get("InstalledVersion", ""),
                    "fixed_version": vuln.get("FixedVersion", ""),
                    "severity": sev,
                    "summary": summary,
                }
            )

    _order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    findings.sort(key=lambda f: _order.get(f["severity"], 9))
    _store_result(host["id"], "trivy", len(pkg_names) or len(findings), findings, conn)
    await _maybe_alert(host["hostname"], findings, conn)
    return "success"


async def _maybe_alert(host_name: str, findings: list, conn: sqlite3.Connection):
    """Sendet CVE-Alert wenn Schweregrad-Schwelle überschritten."""
    try:
        enabled = conn.execute("SELECT value FROM Settings WHERE key='cve_alert_enabled'").fetchone()
        if not enabled or enabled["value"] != "true":
            return
        sev_row = conn.execute("SELECT value FROM Settings WHERE key='cve_alert_severity'").fetchone()
        threshold = (sev_row or {}).get("value", "HIGH")
        critical = sum(1 for f in findings if f["severity"] == "CRITICAL")
        high = sum(1 for f in findings if f["severity"] == "HIGH")
        should_alert = critical > 0 if threshold == "CRITICAL" else (critical + high) > 0
        if not should_alert:
            return
        from notifier import notify_cve_alert

        await notify_cve_alert(host_name, critical, high, findings)
    except Exception as exc:
        log.warning("cve_alert failed", host=host_name, error=str(exc))


async def run_cve_job(job_id: int, hosts: list[dict], scan_method: str = "osv") -> str:
    """Führt CVE-Checks (OSV oder Trivy) für alle übergebenen Hosts durch."""
    _running_cve.add(job_id)
    log.info("start run_cve_job", job_id=job_id, hosts=len(hosts), scan_method=scan_method)
    conn = _db()

    key_row = conn.execute("SELECT value FROM Settings WHERE key='ansible_ssh_key'").fetchone()
    ssh_key = key_row["value"] if key_row else ""

    conn.execute("UPDATE PatchJobs SET status='running', started_at=? WHERE id=?", (_now(), job_id))
    conn.commit()
    await manager.broadcast({"type": "job_update", "job_id": job_id, "status": "running"})

    method_label = "Trivy" if scan_method == "trivy" else "OSV"
    check_fn = _check_one_host_trivy if scan_method == "trivy" else _check_one_host

    overall = "success"
    for host in hosts:
        await manager.broadcast(
            {"type": "job_log", "job_id": job_id, "line": f"[CVE/{method_label}] Prüfe {host['hostname']}…\n"}
        )
        status = await check_fn(host, ssh_key, conn)
        conn.execute(
            "UPDATE PatchResults SET status=?, finished_at=? WHERE job_id=? AND host_id=?",
            (status, _now(), job_id, host["id"]),
        )
        conn.commit()
        await manager.broadcast(
            {"type": "job_log", "job_id": job_id, "line": f"[CVE/{method_label}] {host['hostname']}: {status}\n"}
        )
        if status == "failed":
            overall = "failed"

    conn.execute("UPDATE PatchJobs SET status=?, finished_at=? WHERE id=?", (overall, _now(), job_id))
    conn.commit()
    conn.close()
    _running_cve.discard(job_id)
    log.info("finished run_cve_job", job_id=job_id, status=overall, scan_method=scan_method)
    await manager.broadcast({"type": "job_update", "job_id": job_id, "status": overall})
    return overall
