import json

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
    get_current_user,
    require_admin,
)
from schemas import (
    HostCreate,
    HostUpdate,
)

router = APIRouter(prefix="/hosts", tags=["hosts"])


def _parse_host(row) -> dict:
    d = dict(row)
    if d.get("host_vars"):
        try:
            d["host_vars"] = json.loads(d["host_vars"])
        except (json.JSONDecodeError, TypeError):
            d["host_vars"] = {}
    return d


async def _permitted_host_ids(user: CurrentUser, db: Connection) -> list[int] | None:
    """None → alle Hosts erlaubt (admin/viewer). Liste → nur diese IDs (user-Rolle)."""
    if user.role in ("admin", "viewer"):
        return None
    async with db.execute("SELECT host_id FROM UserHostPermissions WHERE user_id=?", (user.id,)) as cur:
        rows = await cur.fetchall()
    return [r["host_id"] for r in rows]


@router.get("")
async def list_hosts(
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    ids = await _permitted_host_ids(user, db)
    if ids is None:
        async with db.execute("SELECT * FROM Hosts ORDER BY hostname") as cur:
            rows = await cur.fetchall()
    elif ids:
        placeholders = ",".join("?" * len(ids))
        async with db.execute(f"SELECT * FROM Hosts WHERE id IN ({placeholders}) ORDER BY hostname", ids) as cur:
            rows = await cur.fetchall()
    else:
        rows = []
    return [_parse_host(r) for r in rows]


@router.get("/{host_id}")
async def get_host(
    host_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    await _assert_host_access(user, host_id, db)
    async with db.execute("SELECT * FROM Hosts WHERE id=?", (host_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Host not found")
    return _parse_host(row)


@router.post("", status_code=201)
async def create_host(
    body: HostCreate,
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    await db.execute(
        "INSERT INTO Hosts"
        " (hostname, ip, os_type, os_version, ssh_user, ssh_port, group_name, enabled, comment, host_vars)"
        " VALUES (?,?,?,?,?,?,?,?,?,?)",
        (
            body.hostname,
            body.ip,
            body.os_type,
            body.os_version,
            body.ssh_user,
            body.ssh_port,
            body.group_name,
            body.enabled,
            body.comment,
            json.dumps(body.host_vars) if body.host_vars else None,
        ),
    )
    await db.commit()
    async with db.execute("SELECT last_insert_rowid() AS id") as cur:
        row = await cur.fetchone()
    log_action(
        "host_create",
        user_id=actor.id,
        username=actor.username,
        resource_type="host",
        resource_id=body.hostname,
        detail=f"ip={body.ip} os={body.os_type}",
    )
    return {"id": row["id"]}


@router.put("/{host_id}")
async def update_host(
    host_id: int,
    body: HostUpdate,
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    data = body.model_dump()
    host_vars_val = data.pop("host_vars", None)
    fields = {k: v for k, v in data.items() if v is not None}
    if host_vars_val is not None:
        fields["host_vars"] = json.dumps(host_vars_val) if host_vars_val else None
    if not fields:
        raise HTTPException(400, "No fields to update")
    sets = ", ".join(f"{k} = ?" for k in fields)
    await db.execute(f"UPDATE Hosts SET {sets} WHERE id=?", (*fields.values(), host_id))
    await db.commit()
    log_action(
        "host_update",
        user_id=actor.id,
        username=actor.username,
        resource_type="host",
        resource_id=str(host_id),
        detail=str(fields),
    )
    return {"ok": True}


@router.delete("/{host_id}", status_code=204)
async def delete_host(
    host_id: int,
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT hostname FROM Hosts WHERE id=?", (host_id,)) as cur:
        row = await cur.fetchone()
    await db.execute("DELETE FROM Hosts WHERE id=?", (host_id,))
    await db.commit()
    log_action(
        "host_delete",
        user_id=actor.id,
        username=actor.username,
        resource_type="host",
        resource_id=row["hostname"] if row else str(host_id),
    )


@router.get("/groups/list")
async def list_groups(
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    ids = await _permitted_host_ids(user, db)
    if ids is None:
        async with db.execute(
            "SELECT DISTINCT group_name FROM Hosts WHERE group_name IS NOT NULL ORDER BY group_name"
        ) as cur:
            rows = await cur.fetchall()
    elif ids:
        placeholders = ",".join("?" * len(ids))
        sql = (
            f"SELECT DISTINCT group_name FROM Hosts"
            f" WHERE id IN ({placeholders}) AND group_name IS NOT NULL"
            f" ORDER BY group_name"
        )
        async with db.execute(sql, ids) as cur:
            rows = await cur.fetchall()
    else:
        rows = []
    return [r["group_name"] for r in rows]


async def _assert_host_access(user: CurrentUser, host_id: int, db: Connection):
    if user.role in ("admin", "viewer"):
        return
    async with db.execute("SELECT 1 FROM UserHostPermissions WHERE user_id=? AND host_id=?", (user.id, host_id)) as cur:
        if not await cur.fetchone():
            raise HTTPException(403, "Kein Zugriff auf diesen Host")
