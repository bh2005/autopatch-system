"""Gibt die gespeicherten CVE-Ergebnisse als Checkmk-Agent-Ausgabe aus.

Format: eine Sektion ``cve_scanner_run`` für den Lauf und je Host eine Piggyback-Sektion
``cve_scanner``. Das zugehörige Check-Plugin (Checkmk 2.5) liegt unter ``scripts/check_mk_plugin``.
"""

from __future__ import annotations

import json
import pathlib
import re
import sqlite3
import ssl
import time
from datetime import (
    datetime,
    timezone,
)

import httpx

from app.config import config
from app.logger import get_logger

log = get_logger(__name__)

KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
KEV_TTL = 24 * 3600
_SEVERITY_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1, "unrated": 0, "unimportant": -1}


async def _download_kev() -> dict:
    verify = ssl.create_default_context(cafile=config.kev_ca_file) if config.kev_ca_file else True
    async with httpx.AsyncClient(timeout=60, follow_redirects=True, verify=verify) as client:
        resp = await client.get(KEV_URL)
        resp.raise_for_status()
        return resp.json()


async def load_kev(cache_file: pathlib.Path) -> tuple[set | None, bool]:
    """Liefert ``(CVE-Nummern oder None, Fehler?)``. Ist CISA nicht erreichbar,
    wird der letzte Stand weiterverwendet und der Fehler gemeldet."""

    def ids(data: dict) -> set:
        found = {v["cveID"] for v in data.get("vulnerabilities", []) if v.get("cveID")}
        if not found:
            raise ValueError("KEV-Feed ohne Einträge")
        return found

    cached: set | None = None
    try:
        cached = ids(json.loads(cache_file.read_text(encoding="utf-8")))
        if time.time() - cache_file.stat().st_mtime < KEV_TTL:
            return cached, False
    except (OSError, ValueError):
        pass
    try:
        data = await _download_kev()
        fresh = ids(data)
    except Exception as exc:
        log.warning("kev download failed", error=str(exc))
        return cached, True
    try:
        cache_file.write_text(json.dumps(data), encoding="utf-8")
    except OSError as exc:
        log.warning("kev cache not writable", error=str(exc))
    return fresh, False


def _timestamp(value: str) -> int:
    try:
        return int(datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
    except (TypeError, ValueError):
        return 0


def _host_data(row: sqlite3.Row, kev: set | None) -> dict:
    findings = json.loads(row["results_json"] or "[]")
    cves: dict[str, dict] = {}
    incomplete: set[str] = set()
    for item in findings:
        severity = str(item.get("severity", "")).lower()
        severity = severity if severity in _SEVERITY_ORDER else "unrated"
        if item.get("detail_missing"):
            incomplete.add(item.get("package", ""))
        number = item.get("cve_id") or item.get("osv_id", "")
        old = cves.get(number)
        if old is None or _SEVERITY_ORDER[severity] > _SEVERITY_ORDER[old["severity"]]:
            cves[number] = {**item, "severity": severity}

    counts = dict.fromkeys(_SEVERITY_ORDER, 0)
    for item in cves.values():
        counts[item["severity"]] += 1

    def listed(number: str) -> bool:
        return bool(kev) and number in kev

    def exploited(number: str) -> bool:
        # "unimportant" nur, wenn kein anderes Paket dieselbe CVE höher einstuft
        return listed(number) and cves[number]["severity"] != "unimportant"

    ranked = sorted(cves, key=lambda n: (exploited(n), _SEVERITY_ORDER[cves[n]["severity"]]), reverse=True)
    return {
        "scan_ts": _timestamp(row["checked_at"]),
        "inventory_ts": 0,
        "readable": True,
        "packages": row["total_packages"],
        "failed": len(incomplete),
        **counts,
        "kev": None if kev is None else sum(1 for n in cves if exploited(n)),
        "kev_unimportant": sum(1 for n in cves if listed(n) and not exploited(n)),
        "top": [
            f"{n} {cves[n].get('package', '')} {cves[n].get('version', '')}"
            f" ({cves[n]['severity']}{', KEV' if exploited(n) else ''})"
            for n in ranked[:10]
        ],
    }


def build_output(conn: sqlite3.Connection, kev: set | None, kev_error: bool) -> str:
    """Agent-Ausgabe aus dem jeweils letzten CVE-Check aller aktiven Hosts."""
    rows = conn.execute("""
        SELECT h.hostname, c.checked_at, c.ecosystem, c.total_packages, c.results_json
        FROM Hosts h
        LEFT JOIN CVEChecks c ON c.id = (
            SELECT id FROM CVEChecks cc WHERE cc.host_id = h.id
            ORDER BY cc.checked_at DESC, cc.id DESC LIMIT 1
        )
        WHERE h.enabled = 1
        ORDER BY h.hostname
        """).fetchall()

    def dump(obj: dict) -> str:
        return json.dumps(obj, separators=(",", ":"))

    sections: list[str] = []
    hosts = incomplete = unchecked = unsupported = newest = 0
    for row in rows:
        if row["checked_at"] is None:
            unchecked += 1
            continue
        # ohne Ökosystem wurde nichts abgefragt – das darf nicht als "sauber" erscheinen
        if row["ecosystem"] == "unsupported" or not row["total_packages"]:
            unsupported += 1
            continue
        data = _host_data(row, kev)
        hosts += 1
        incomplete += 1 if data["failed"] else 0
        newest = max(newest, data["scan_ts"])
        name = re.sub(r"[^A-Za-z0-9._-]", "_", row["hostname"])
        sections += [f"<<<<{name}>>>>", "<<<cve_scanner:sep(0)>>>", dump(data), "<<<<>>>>"]

    run = {
        "scan_ts": newest,
        "hosts": hosts,
        "sources": ["AutoPatch"] + ([] if kev is None else ["KEV"]),
        "errors": {"KEV": 1} if kev_error else {},
        "incomplete": incomplete,
        "unreadable": 0,
        "unchecked": unchecked,
        "unsupported": unsupported,
    }
    return "\n".join(["<<<cve_scanner_run:sep(0)>>>", dump(run), *sections]) + "\n"
