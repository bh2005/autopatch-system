"""CVE-Feed — prüft installierte Pakete gegen OSV-Advisories (Debian, Ubuntu, SUSE)."""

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
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from database import DB_PATH
from deps import (
    get_current_user,
    require_admin,
)

router = APIRouter(prefix="/cve", tags=["cve"])

OSV_BATCH_URL = "https://api.osv.dev/v1/querybatch"
OSV_CHUNK_SIZE = 1000  # OSV API max queries per request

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


async def _run(ssh, cmd: str) -> str:
    try:
        r = await ssh.run(cmd, check=False)
        return (r.stdout or "").strip()
    except Exception:
        return ""


def _ecosystem(os_type: str, version_id: str) -> str:
    v = version_id.strip().lower()
    if os_type == "debian":
        return _DEBIAN_ECOSYSTEM.get(v, f"Debian:{v}" if v else "")
    if os_type == "ubuntu":
        return _UBUNTU_ECOSYSTEM.get(v, f"Ubuntu:{v} LTS" if v else "")
    return ""


def _cvss3_score(vector: str) -> float | None:
    """Parse a CVSS v3 vector string and calculate the base score (0.0–10.0)."""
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
    """Extract highest CVSS severity from an OSV vulnerability object."""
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

    _urgency_map = {
        "CRITICAL": "CRITICAL",
        "HIGH": "HIGH",
        "MEDIUM": "MEDIUM",
        "LOW": "LOW",
        "UNIMPORTANT": "LOW",
    }

    # Top-level database_specific / ecosystem_specific (Ubuntu priority etc.)
    for spec_key in ("database_specific", "ecosystem_specific"):
        spec = vuln.get(spec_key) or {}
        raw = (spec.get("severity") or spec.get("ubuntu_priority") or spec.get("urgency") or "").upper()
        if raw in _urgency_map:
            return _urgency_map[raw]

    # Per-affected-package ecosystem_specific.urgency (Debian uses this field)
    for affected in vuln.get("affected", []):
        for spec_key in ("ecosystem_specific", "database_specific"):
            spec = affected.get(spec_key) or {}
            raw = (spec.get("urgency") or spec.get("severity") or "").upper()
            if raw in _urgency_map:
                return _urgency_map[raw]

    return "UNKNOWN"


def _store(host_id: int, ecosystem: str, pkg_count: int, findings: list) -> dict:
    counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for f in findings:
        k = f["severity"].upper()
        if k in counts:
            counts[k] += 1

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn = _db()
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
            now,
        ),
    )
    conn.commit()
    conn.close()
    return {
        "host_id": host_id,
        "ecosystem": ecosystem,
        "total_packages": pkg_count,
        "critical_count": counts["CRITICAL"],
        "high_count": counts["HIGH"],
        "medium_count": counts["MEDIUM"],
        "low_count": counts["LOW"],
        "checked_at": now,
        "findings": findings,
    }


@router.post("/check/{host_id}")
async def check_host(host_id: int, _=Depends(require_admin)):
    """SSH → collect packages → query OSV API → store + return results."""
    conn = _db()
    row = conn.execute(
        "SELECT hostname, ip, ssh_user, ssh_port, os_type" " FROM Hosts WHERE id=? AND enabled=1",
        (host_id,),
    ).fetchone()
    key_row = conn.execute("SELECT value FROM Settings WHERE key='ansible_ssh_key'").fetchone()
    conn.close()

    if not row:
        raise HTTPException(404, "Host nicht gefunden oder deaktiviert")

    ssh_key = key_row[0] if key_row else ""
    client_keys = [ssh_key] if ssh_key and pathlib.Path(ssh_key).exists() else []

    try:
        async with asyncssh.connect(
            row["ip"],
            port=int(row["ssh_port"]),
            username=row["ssh_user"],
            client_keys=client_keys,
            known_hosts=None,
            connect_timeout=15,
        ) as ssh:
            version_id = await _run(
                ssh,
                "grep '^VERSION_ID' /etc/os-release | cut -d= -f2 | tr -d '\"'",
            )
            os_type = row["os_type"]
            eco = _ecosystem(os_type, version_id)

            if os_type in ("debian", "ubuntu"):
                pkg_raw = await _run(
                    ssh,
                    "dpkg-query -W -f='${Package} ${Version}\\n' 2>/dev/null",
                )
            else:
                pkg_raw = await _run(
                    ssh,
                    r"rpm -qa --queryformat '%{NAME} %{VERSION}-%{RELEASE}\n' 2>/dev/null",
                )

    except asyncssh.PermissionDenied:
        raise HTTPException(403, "SSH: Zugriff verweigert — Key prüfen")
    except asyncssh.Error as exc:
        raise HTTPException(502, f"SSH-Fehler: {exc}")
    except Exception as exc:
        raise HTTPException(502, f"Verbindungsfehler: {exc}")

    packages: dict[str, str] = {}
    for line in pkg_raw.splitlines():
        parts = line.split(" ", 1)
        if len(parts) == 2:
            name = parts[0].strip().split(":")[0]  # strip :amd64 suffix
            packages[name] = parts[1].strip()

    if not packages:
        raise HTTPException(422, "Keine Pakete gefunden — SSH-Verbindung oder OS-Typ prüfen")

    if not eco:
        return _store(host_id, "unsupported", len(packages), [])

    pkg_list = list(packages.items())
    chunks = [pkg_list[i : i + OSV_CHUNK_SIZE] for i in range(0, len(pkg_list), OSV_CHUNK_SIZE)]

    # Phase 1: querybatch WITH version → get per-package vuln IDs (version-filtered)
    pkg_vuln_ids: list[list[str]] = [[] for _ in pkg_list]
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            for c_start, chunk in enumerate(chunks):
                queries = [{"version": ver, "package": {"name": name, "ecosystem": eco}} for name, ver in chunk]
                resp = await client.post(OSV_BATCH_URL, json={"queries": queries})
                resp.raise_for_status()
                for i, result in enumerate(resp.json().get("results", [])):
                    abs_i = c_start * OSV_CHUNK_SIZE + i
                    pkg_vuln_ids[abs_i] = [v["id"] for v in result.get("vulns", []) if "id" in v]
    except httpx.TimeoutException:
        raise HTTPException(504, "OSV API Timeout (Phase 1) — bitte später erneut versuchen")
    except Exception as exc:
        raise HTTPException(502, f"OSV API Fehler: {exc}")

    # Phase 2: fetch full vuln data for unique IDs (ecosystem_specific/urgency lives here)
    unique_ids = {vid for ids in pkg_vuln_ids for vid in ids}
    vuln_cache: dict[str, dict] = {}

    if unique_ids:
        sem = asyncio.Semaphore(30)

        async def _fetch_vuln(client: httpx.AsyncClient, vid: str) -> None:
            async with sem:
                try:
                    r = await client.get(f"https://api.osv.dev/v1/vulns/{vid}")
                    r.raise_for_status()
                    vuln_cache[vid] = r.json()
                except Exception:
                    vuln_cache[vid] = {"id": vid}

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                await asyncio.gather(*[_fetch_vuln(client, vid) for vid in unique_ids])
        except Exception as exc:
            raise HTTPException(502, f"OSV API Fehler (Phase 2): {exc}")

    # Phase 3: build findings from full vuln objects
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

    # Sort: CRITICAL → HIGH → MEDIUM → LOW → rest
    _order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    findings.sort(key=lambda f: _order.get(f["severity"], 9))

    return _store(host_id, eco, len(packages), findings)


@router.post("/trivy/{host_id}")
async def trivy_check(host_id: int, _=Depends(require_admin)):
    """SSH → `trivy rootfs --scanners vuln --vuln-type os /` auf dem Remote-Host ausführen."""
    conn = _db()
    row = conn.execute(
        "SELECT hostname, ip, ssh_user, ssh_port FROM Hosts WHERE id=? AND enabled=1",
        (host_id,),
    ).fetchone()
    key_row = conn.execute("SELECT value FROM Settings WHERE key='ansible_ssh_key'").fetchone()
    conn.close()

    if not row:
        raise HTTPException(404, "Host nicht gefunden oder deaktiviert")

    ssh_key = key_row[0] if key_row else ""
    client_keys = [ssh_key] if ssh_key and pathlib.Path(ssh_key).exists() else []

    try:
        async with asyncssh.connect(
            row["ip"],
            port=int(row["ssh_port"]),
            username=row["ssh_user"],
            client_keys=client_keys,
            known_hosts=None,
            connect_timeout=15,
        ) as ssh:
            which = await _run(ssh, "which trivy 2>/dev/null || command -v trivy 2>/dev/null")
            if not which:
                raise HTTPException(
                    422,
                    "Trivy ist auf diesem Host nicht installiert — "
                    "https://trivy.dev/latest/getting-started/installation/",
                )
            proc = await asyncio.wait_for(
                ssh.run(
                    "trivy rootfs --scanners vuln --vuln-type os --format json --quiet --timeout 5m /",
                    check=False,
                ),
                timeout=360,
            )
            raw = (proc.stdout or "").strip()

    except asyncio.TimeoutError:
        raise HTTPException(504, "Trivy-Scan Timeout (6 min) überschritten")
    except asyncssh.PermissionDenied:
        raise HTTPException(403, "SSH: Zugriff verweigert — Key prüfen")
    except asyncssh.Error as exc:
        raise HTTPException(502, f"SSH-Fehler: {exc}")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, f"Verbindungsfehler: {exc}")

    try:
        trivy_data = json.loads(raw)
    except Exception:
        raise HTTPException(502, "Trivy-Ausgabe konnte nicht geparst werden — JSON erwartet")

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

    return _store(host_id, "trivy", len(pkg_names) or len(findings), findings)


@router.get("/check/{host_id}")
async def get_check(host_id: int, _=Depends(get_current_user)):
    """Letztes gespeichertes Ergebnis für einen Host."""
    conn = _db()
    row = conn.execute(
        "SELECT * FROM CVEChecks WHERE host_id=? ORDER BY checked_at DESC LIMIT 1",
        (host_id,),
    ).fetchone()
    conn.close()
    if not row:
        return None
    data = dict(row)
    data["findings"] = json.loads(data.pop("results_json", "[]"))
    return data


@router.get("/history/{host_id}")
async def get_history(host_id: int, _=Depends(get_current_user)):
    """Letzte 5 CVE-Check-Ergebnisse für einen Host (nur Summary, kein findings-JSON)."""
    conn = _db()
    rows = conn.execute(
        """SELECT id, checked_at, ecosystem, total_packages,
                  critical_count, high_count, medium_count, low_count
           FROM CVEChecks WHERE host_id=?
           ORDER BY checked_at DESC LIMIT 5""",
        (host_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.get("/summary")
async def summary(_=Depends(get_current_user)):
    """Letzter CVE-Check je Host — für die Übersichtsseite."""
    conn = _db()
    rows = conn.execute(
        """
        SELECT c.host_id, h.hostname, h.ip, h.os_type, h.group_name,
               c.checked_at, c.ecosystem, c.total_packages,
               c.critical_count, c.high_count, c.medium_count, c.low_count
        FROM CVEChecks c
        JOIN Hosts h ON h.id = c.host_id
        WHERE c.id = (
            SELECT id FROM CVEChecks cc
            WHERE cc.host_id = c.host_id
            ORDER BY cc.checked_at DESC LIMIT 1
        )
        ORDER BY c.critical_count DESC, c.high_count DESC, h.hostname
        """
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
