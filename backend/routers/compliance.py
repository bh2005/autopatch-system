"""Compliance Score pro Host: kombiniert CVE-Daten + Patch-Alter."""

from __future__ import annotations

import json
from datetime import (
    datetime,
    timezone,
)

from aiosqlite import Connection
from fastapi import (
    APIRouter,
    Depends,
)

from database import get_db
from deps import (
    CurrentUser,
    get_current_user,
)

router = APIRouter(prefix="/compliance", tags=["compliance"])

_SCORE_ORDER = {"F": 0, "D": 1, "C": 2, "B": 3, "A": 4, "UNKNOWN": -1}


def _calc_score(fixable_critical: int, high: int, last_patch_days: int | None) -> str:
    if fixable_critical > 0:
        return "F"
    if high > 0:
        return "D"
    if last_patch_days is None:
        return "UNKNOWN"
    if last_patch_days > 90:
        return "C"
    if last_patch_days > 30:
        return "B"
    return "A"


def _patch_age(ts: str | None) -> int | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - dt).days
    except Exception:
        return None


@router.get("/summary")
async def compliance_summary(
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    async with db.execute(
        "SELECT id, hostname, os_type, group_name, status FROM Hosts" " WHERE enabled=1 ORDER BY hostname"
    ) as cur:
        hosts = [dict(r) for r in await cur.fetchall()]

    result = []
    for h in hosts:
        hid = h["id"]

        async with db.execute(
            "SELECT critical_count, high_count, medium_count, checked_at, results_json"
            " FROM CVEChecks WHERE host_id=? ORDER BY checked_at DESC LIMIT 1",
            (hid,),
        ) as cur:
            cve = await cur.fetchone()

        async with db.execute(
            """SELECT MAX(pr.finished_at) AS last_patch
               FROM PatchResults pr JOIN PatchJobs pj ON pj.id=pr.job_id
               WHERE pr.host_id=? AND pr.status='success' AND pj.job_type='patch'""",
            (hid,),
        ) as cur:
            patch_row = await cur.fetchone()

        critical = cve["critical_count"] if cve else 0
        high = cve["high_count"] if cve else 0
        medium = cve["medium_count"] if cve else 0
        cve_checked_at = cve["checked_at"] if cve else None
        last_patch_ts = patch_row["last_patch"] if patch_row else None
        last_patch_days = _patch_age(last_patch_ts)

        fixable_critical = 0
        if cve and cve["results_json"]:
            try:
                findings = json.loads(cve["results_json"])
                fixable_critical = sum(
                    1 for f in findings
                    if f.get("severity", "").upper() == "CRITICAL"
                    and f.get("fixed_version", "")
                )
            except Exception:
                fixable_critical = critical

        result.append(
            {
                "host_id": hid,
                "hostname": h["hostname"],
                "os_type": h["os_type"],
                "group_name": h["group_name"],
                "host_status": h["status"],
                "score": _calc_score(fixable_critical, high, last_patch_days),
                "cve_critical": critical,
                "cve_critical_fixable": fixable_critical,
                "cve_high": high,
                "cve_medium": medium,
                "cve_checked_at": cve_checked_at,
                "last_patch_days": last_patch_days,
            }
        )

    result.sort(key=lambda x: (_SCORE_ORDER.get(x["score"], -1), x["hostname"]))
    return result


@router.get("/host/{host_id}/packages")
async def host_packages(
    host_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    """Neuester Paket-Snapshot eines Hosts."""
    async with db.execute(
        "SELECT packages, recorded_at, job_id"
        " FROM HostPackageSnapshots WHERE host_id=? ORDER BY recorded_at DESC LIMIT 1",
        (host_id,),
    ) as cur:
        row = await cur.fetchone()
    if not row:
        return {"recorded_at": None, "packages": []}
    pkgs = json.loads(row["packages"])
    return {
        "recorded_at": row["recorded_at"],
        "job_id": row["job_id"],
        "packages": [{"name": k, "version": v} for k, v in sorted(pkgs.items())],
    }


@router.get("/host/{host_id}/diff")
async def host_patch_diffs(
    host_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    """Liefert Paket-Diffs der letzten 10 Patch-Jobs für einen Host."""
    async with db.execute(
        """SELECT pr.packages_diff, pr.finished_at, pj.name AS job_name, pj.id AS job_id
           FROM PatchResults pr JOIN PatchJobs pj ON pj.id=pr.job_id
           WHERE pr.host_id=? AND pr.packages_diff IS NOT NULL AND pj.job_type='patch'
           ORDER BY pr.finished_at DESC LIMIT 10""",
        (host_id,),
    ) as cur:
        rows = await cur.fetchall()

    return [
        {
            "job_id": r["job_id"],
            "job_name": r["job_name"],
            "finished_at": r["finished_at"],
            "diff": json.loads(r["packages_diff"]),
        }
        for r in rows
    ]
