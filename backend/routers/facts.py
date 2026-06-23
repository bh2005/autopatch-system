"""Facts-Collector — sammelt Systeminformationen von einem Host via SSH."""

import pathlib
import sqlite3

import asyncssh
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from database import DB_PATH
from deps import require_admin

router = APIRouter(prefix="/facts", tags=["facts"])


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


def _int(s: str) -> int:
    try:
        return int(s)
    except Exception:
        return 0


@router.post("/{host_id}")
async def collect(host_id: int, _=Depends(require_admin)):
    conn = _db()
    row = conn.execute(
        "SELECT hostname, ip, ssh_user, ssh_port, os_type FROM Hosts WHERE id=? AND enabled=1",
        (host_id,),
    ).fetchone()
    key_row = conn.execute("SELECT value FROM Settings WHERE key='ansible_ssh_key'").fetchone()
    # keep connection open — we'll write os_version back after SSH

    if not row:
        conn.close()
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
        ) as ssh:
            kernel = await _run(ssh, "uname -r")
            arch = await _run(ssh, "uname -m")
            cpu_model = await _run(ssh, "grep 'model name' /proc/cpuinfo | head -1 | cut -d: -f2- | xargs")
            cpu_cores = await _run(ssh, "nproc")
            mem_raw = await _run(ssh, "free -m | awk 'NR==2{print $2,$3,$4}'")
            mem = mem_raw.split()
            disk_raw = await _run(ssh, "df -h / | awk 'NR==2{print $2,$3,$4,$5}'")
            disk = disk_raw.split()
            uptime_out = await _run(ssh, "uptime -p 2>/dev/null || uptime")
            load_avg = await _run(ssh, "cat /proc/loadavg | cut -d' ' -f1-3")
            os_release = await _run(ssh, "grep PRETTY_NAME /etc/os-release | cut -d= -f2 | tr -d '\"'")
            version_id = await _run(ssh, "grep '^VERSION_ID' /etc/os-release | cut -d= -f2 | tr -d '\"'")

            os_type = row["os_type"]
            if os_type in ("debian", "ubuntu"):
                pkg_total = await _run(ssh, "dpkg -l 2>/dev/null | grep -c '^ii' || echo 0")
                pkg_upgradable = await _run(ssh, "apt list --upgradable 2>/dev/null | grep -c '/' || echo 0")
                pkg_manager = "apt"
            else:
                pkg_total = await _run(ssh, "rpm -qa 2>/dev/null | wc -l || echo 0")
                pkg_upgradable = await _run(ssh, "zypper lu 2>/dev/null | grep -c '^v ' || echo 0")
                pkg_manager = "zypper"

        if version_id:
            conn.execute("UPDATE Hosts SET os_version=? WHERE id=?", (version_id, host_id))
            conn.commit()
        conn.close()

        return {
            "host_id": host_id,
            "hostname": row["hostname"],
            "os_release": os_release or row["os_type"],
            "os_version": version_id or None,
            "kernel": kernel,
            "arch": arch,
            "cpu_model": cpu_model,
            "cpu_cores": _int(cpu_cores),
            "memory": {
                "total_mb": _int(mem[0]) if len(mem) > 0 else 0,
                "used_mb": _int(mem[1]) if len(mem) > 1 else 0,
                "free_mb": _int(mem[2]) if len(mem) > 2 else 0,
            },
            "disk": {
                "size": disk[0] if len(disk) > 0 else "?",
                "used": disk[1] if len(disk) > 1 else "?",
                "avail": disk[2] if len(disk) > 2 else "?",
                "percent": disk[3] if len(disk) > 3 else "?",
            },
            "uptime": uptime_out,
            "load_avg": load_avg,
            "packages": {
                "manager": pkg_manager,
                "total": _int(pkg_total),
                "upgradable": _int(pkg_upgradable),
            },
        }

    except asyncssh.PermissionDenied:
        conn.close()
        raise HTTPException(403, "SSH: Zugriff verweigert — Key prüfen")
    except asyncssh.Error as e:
        conn.close()
        raise HTTPException(502, f"SSH-Fehler: {e}")
    except Exception as e:
        conn.close()
        raise HTTPException(502, f"Verbindungsfehler: {e}")
