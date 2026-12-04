"""Gemeinsame Hilfen für den CVE-Check: Paketliste mit Quellpaket-Namen und OSV-Abfrage.

Die OSV-Daten für Debian und Ubuntu sind unter dem Namen des **Quellpakets** abgelegt
(``openssh``), installiert sind Binärpakete (``openssh-server``). Wird mit dem Binärnamen
abgefragt, bleiben Funde aus.
"""

from __future__ import annotations

import re

DPKG_QUERY_CMD = (
    "dpkg-query -W -f='${db:Status-Abbrev}\\t${Package}\\t${source:Package}\\t${source:Version}\\n' 2>/dev/null"
    '; echo "RUNNING_KERNEL $(uname -r)"'
)
RPM_QUERY_CMD = r"rpm -qa --queryformat '%{NAME} %{VERSION}-%{RELEASE}\n' 2>/dev/null"

_MAX_PAGES = 50


def package_query_cmd(os_type: str) -> str:
    return DPKG_QUERY_CMD if os_type in ("debian", "ubuntu") else RPM_QUERY_CMD


def parse_packages(os_type: str, raw: str) -> tuple[dict, int]:
    """Liefert ``({(name, version): [binärpakete]}, anzahl installierter Binärpakete)``.

    Bei dpkg ist ``name``/``version`` das Quellpaket. Nur installierte Pakete zählen
    (Status ``ii``/``hi``), keine Reste mit bloßer Konfiguration.
    """
    packages: dict[tuple[str, str], list[str]] = {}
    count = 0
    running = ""
    for line in raw.splitlines():
        if line.startswith("RUNNING_KERNEL "):
            running = line.split(" ", 1)[1].strip()
            continue
        if os_type in ("debian", "ubuntu"):
            parts = [p.strip() for p in line.split("\t")]
            if len(parts) != 4 or len(parts[0]) < 2 or parts[0][1] != "i":
                continue
            _, binary, source, version = parts
            source = source or binary
            # Signierte Kernel haben eigene Quellpakete (linux-signed-amd64, "6.1.1+1"),
            # OSV führt sie unter "linux" mit "6.1.1-1".
            if source.startswith("linux-signed-"):
                source = "linux"
                version = re.sub(r"\+(\d+)(?=$|~)", r"-\1", version)
        else:
            parts = line.split(" ", 1)
            if len(parts) != 2:
                continue
            binary, version = parts[0].strip(), parts[1].strip()
            source = binary
        if not source or not version:
            continue
        count += 1
        binaries = packages.setdefault((source, version), [])
        if binary not in binaries:
            binaries.append(binary)
    _only_running_kernel(packages, running)
    return packages, count


def _only_running_kernel(packages: dict, running: str) -> None:
    """Ältere, noch installierte Kernel sind nicht aktiv und würden jede Kernel-CVE
    vervielfachen: von der Quelle ``linux`` zählt nur die Version des laufenden Kernels.
    Ist dessen Paket nicht installiert (Container, fremder Kernel), bleibt alles stehen."""
    image = f"linux-image-{running}"
    active = {key for key, binaries in packages.items() if key[0] == "linux" and image in binaries}
    if running and active:
        for key in [k for k in packages if k[0] == "linux" and k not in active]:
            del packages[key]


async def query_vuln_ids(client, url: str, pkg_list: list, ecosystem: str, chunk_size: int = 1000) -> list[list[str]]:
    """OSV ``querybatch`` für ``[(name, version), ...]``, inklusive Folgeseiten.

    Fehler werden nicht abgefangen: ein unvollständiges Ergebnis darf nicht wie
    ein sauberer Host aussehen.
    """
    result: list[list[str]] = [[] for _ in pkg_list]
    pending = [
        (i, {"version": version, "package": {"name": name, "ecosystem": ecosystem}})
        for i, (name, version) in enumerate(pkg_list)
    ]
    for _ in range(_MAX_PAGES):
        if not pending:
            return result
        following = []
        for start in range(0, len(pending), chunk_size):
            chunk = pending[start : start + chunk_size]
            resp = await client.post(url, json={"queries": [query for _, query in chunk]})
            resp.raise_for_status()
            answers = resp.json().get("results", [])
            if len(answers) != len(chunk):
                raise RuntimeError("OSV: unvollständige Antwort")
            for (index, query), answer in zip(chunk, answers):
                result[index] += [v["id"] for v in answer.get("vulns", []) if "id" in v]
                if answer.get("next_page_token"):
                    following.append((index, {**query, "page_token": answer["next_page_token"]}))
        pending = following
    if pending:
        raise RuntimeError("OSV: zu viele Folgeseiten")
    return result


def cve_id(vuln: dict, osv_id: str) -> str:
    """CVE-Nummer zu einem OSV-Eintrag; Debian nennt sie unter ``upstream``."""
    candidates = list(vuln.get("aliases", [])) + list(vuln.get("upstream", []))
    candidates.append(re.sub(r"^(DEBIAN|UBUNTU)-", "", osv_id))
    return next((c for c in candidates if c.startswith("CVE-")), osv_id)


def is_unimportant(vuln: dict, name: str, ecosystem: str) -> bool:
    """Führt das Debian-Sicherheitsteam den Eintrag für dieses Quellpaket und Release als
    ``unimportant`` (z. B. betroffener Code wird im Debian-Paket nicht verwendet)?"""
    if not ecosystem.startswith("Debian"):
        return False
    return any(
        affected.get("package", {}).get("name") == name
        and affected.get("package", {}).get("ecosystem") == ecosystem
        and str((affected.get("ecosystem_specific") or {}).get("urgency", "")).lower() == "unimportant"
        for affected in vuln.get("affected", [])
    )


def finding(
    osv_id: str, vuln: dict, name: str, version: str, binaries: list, severity: str, ecosystem: str = ""
) -> dict:
    summary = vuln.get("summary") or vuln.get("details", "")
    if len(summary) > 160:
        summary = summary[:157] + "…"
    item = {
        "cve_id": cve_id(vuln, osv_id),
        "osv_id": osv_id,
        "package": name,
        "version": version,
        "binaries": binaries,
        "severity": severity,
        "summary": summary,
    }
    if is_unimportant(vuln, name, ecosystem):  # eigene Kategorie, zählt nicht als Critical/High
        item["cvss_severity"] = severity
        item["severity"] = "UNIMPORTANT"
    if set(vuln) <= {"id"}:  # Details konnten nicht geladen werden
        item["detail_missing"] = True
    return item
