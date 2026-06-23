"""Liest die Ansible YAML-Inventory-Datei und importiert Hosts in die DB.

Gruppen-zu-OS-Mapping (konvention-basiert):
  *debian*  → os_type=debian
  *ubuntu*  → os_type=ubuntu
  *suse*    → os_type=suse
  *sles*    → os_type=suse
  sonst     → os_type=debian  (mit Warnung)
"""

import pathlib
from typing import Iterator

import yaml
from aiosqlite import Connection
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from audit import log_action
from database import get_db
from deps import (
    CurrentUser,
    require_admin,
)

router = APIRouter(prefix="/inventory-sync", tags=["inventory-sync"])


def _guess_os(group_name: str) -> str:
    g = group_name.lower()
    if "ubuntu" in g:
        return "ubuntu"
    if "suse" in g:
        return "suse"
    if "sles" in g:
        return "suse"
    if "debian" in g:
        return "debian"
    return "debian"


def _walk_group(
    group_data: dict,
    group_name: str,
    parent_os: str | None = None,
) -> Iterator[dict]:
    """Rekursiv alle Hosts aus einer Gruppe extrahieren."""
    os_type = parent_os or _guess_os(group_name)

    hosts_block = group_data.get("hosts") or {}
    for hostname, host_vars in (hosts_block or {}).items():
        hv = host_vars or {}
        yield {
            "hostname": hostname,
            "ip": hv.get("ansible_host", hostname),
            "os_type": hv.get("autopatch_os", os_type),
            "os_version": hv.get("os_version"),
            "ssh_user": hv.get("ansible_user", "ansible"),
            "ssh_port": int(hv.get("ansible_port", 22)),
            "group_name": group_name if group_name not in ("all", "ungrouped") else None,
        }

    for child_name, child_data in (group_data.get("children") or {}).items():
        # children erben den OS-Typ vom Parent nur wenn der Group-Name nichts verrät
        child_os = (
            _guess_os(child_name)
            if any(k in child_name.lower() for k in ("debian", "ubuntu", "suse", "sles"))
            else os_type
        )
        yield from _walk_group(child_data or {}, child_name, child_os)


def parse_inventory(path: pathlib.Path) -> list[dict]:
    """Gibt eine Liste von Host-Dicts zurück, Duplikate (gleicher hostname) werden zusammengeführt."""
    text = path.read_text(encoding="utf-8")
    data = yaml.safe_load(text) or {}

    seen: dict[str, dict] = {}
    for group_name, group_data in data.items():
        for host in _walk_group(group_data or {}, group_name):
            seen[host["hostname"]] = host

    return list(seen.values())


@router.get("/preview")
async def preview(
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    """Zeigt was importiert werden würde – ohne DB-Änderung."""
    path = await _inventory_path(db)
    if not path.exists():
        raise HTTPException(404, f"Inventory-Datei nicht gefunden: {path}")
    hosts = parse_inventory(path)
    return {"path": str(path), "count": len(hosts), "hosts": hosts}


@router.post("")
async def sync(
    body: dict = {},  # {"mode": "merge" | "replace"}
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    """Importiert Hosts aus der Ansible-Inventory-Datei.

    mode=merge (Standard): neue Hosts anlegen, bestehende aktualisieren.
    mode=replace:          alle Hosts löschen und neu anlegen.
    """
    path = await _inventory_path(db)
    if not path.exists():
        raise HTTPException(404, f"Inventory-Datei nicht gefunden: {path}")

    hosts = parse_inventory(path)
    if not hosts:
        raise HTTPException(400, "Keine Hosts in der Inventory-Datei gefunden")

    mode = body.get("mode", "merge")
    created = 0
    updated = 0

    if mode == "replace":
        await db.execute("DELETE FROM Hosts")
        await db.commit()

    for h in hosts:
        async with db.execute("SELECT id FROM Hosts WHERE hostname=?", (h["hostname"],)) as cur:
            existing = await cur.fetchone()

        if existing:
            await db.execute(
                """UPDATE Hosts SET ip=?, os_type=?, os_version=?, ssh_user=?, ssh_port=?, group_name=?
                   WHERE hostname=?""",
                (h["ip"], h["os_type"], h["os_version"], h["ssh_user"], h["ssh_port"], h["group_name"], h["hostname"]),
            )
            updated += 1
        else:
            await db.execute(
                """INSERT INTO Hosts (hostname, ip, os_type, os_version, ssh_user, ssh_port, group_name)
                   VALUES (?,?,?,?,?,?,?)""",
                (h["hostname"], h["ip"], h["os_type"], h["os_version"], h["ssh_user"], h["ssh_port"], h["group_name"]),
            )
            created += 1

    await db.commit()
    log_action(
        "inventory_sync",
        user_id=actor.id,
        username=actor.username,
        resource_type="host",
        detail=f"mode={mode} created={created} updated={updated}",
    )

    return {
        "ok": True,
        "mode": mode,
        "created": created,
        "updated": updated,
        "total": len(hosts),
    }


async def _inventory_path(db: Connection) -> pathlib.Path:
    async with db.execute("SELECT value FROM Settings WHERE key='ansible_inventory'") as cur:
        row = await cur.fetchone()
    return pathlib.Path(row["value"] if row else "/app/ansible/inventory/hosts.yml")
