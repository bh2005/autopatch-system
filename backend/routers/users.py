import re
from typing import (
    Literal,
    Optional,
)

from aiosqlite import Connection
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)
from pydantic import (
    BaseModel,
    Field,
    field_validator,
)

from auth import hash_password
from database import get_db
from deps import (
    CurrentUser,
    get_current_user,
    require_admin,
)

router = APIRouter(prefix="/users", tags=["users"])

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.\-@]+$")


class UserCreate(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    full_name: Optional[str] = Field(None, max_length=128)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["admin", "user", "viewer"] = "viewer"
    enabled: int = Field(1, ge=0, le=1)

    @field_validator("username")
    @classmethod
    def chk_username(cls, v: str) -> str:
        v = v.strip()
        if not _USERNAME_RE.match(v):
            raise ValueError("Benutzername: nur Buchstaben, Ziffern, _, ., -, @ erlaubt")
        return v


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, max_length=128)
    role: Optional[Literal["admin", "user", "viewer"]] = None
    enabled: Optional[int] = Field(None, ge=0, le=1)
    password: Optional[str] = Field(None, min_length=8, max_length=128)


@router.get("")
async def list_users(
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    async with db.execute(
        "SELECT id, username, full_name, role, enabled, auth_source, created_at FROM Users ORDER BY username"
    ) as cur:
        rows = await cur.fetchall()
    users = [dict(r) for r in rows]
    # Host-Permissions je User anhängen
    for u in users:
        async with db.execute("SELECT host_id FROM UserHostPermissions WHERE user_id=?", (u["id"],)) as cur:
            u["host_ids"] = [r["host_id"] for r in await cur.fetchall()]
    return users


@router.post("", status_code=201)
async def create_user(
    body: UserCreate,
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    await db.execute(
        "INSERT INTO Users (username, full_name, password_hash, role, enabled) VALUES (?,?,?,?,?)",
        (body.username, body.full_name, hash_password(body.password), body.role, body.enabled),
    )
    await db.commit()
    async with db.execute("SELECT last_insert_rowid() AS id") as cur:
        row = await cur.fetchone()
    return {"id": row["id"]}


@router.put("/{user_id}")
async def update_user(
    user_id: int,
    body: UserUpdate,
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    fields = {}
    if body.full_name is not None:
        fields["full_name"] = body.full_name
    if body.role is not None:
        fields["role"] = body.role
    if body.enabled is not None:
        fields["enabled"] = body.enabled
    if body.password is not None:
        fields["password_hash"] = hash_password(body.password)

    if fields:
        sets = ", ".join(f"{k} = ?" for k in fields)
        await db.execute(f"UPDATE Users SET {sets} WHERE id=?", (*fields.values(), user_id))
        await db.commit()
    return {"ok": True}


@router.delete("/{user_id}", status_code=204)
async def delete_user(
    user_id: int,
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    if user_id == actor.id:
        raise HTTPException(400, "Eigenen Account nicht löschbar")
    await db.execute("DELETE FROM Users WHERE id=?", (user_id,))
    await db.commit()


# ── Host-Permissions für 'user'-Rolle ──────────────────────────────────────


@router.put("/{user_id}/hosts")
async def set_host_permissions(
    user_id: int,
    body: dict,  # {"host_ids": [1, 2, 3]}
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    """Ersetzt alle Host-Permissions eines Users komplett."""
    host_ids: list[int] = body.get("host_ids", [])
    await db.execute("DELETE FROM UserHostPermissions WHERE user_id=?", (user_id,))
    for hid in host_ids:
        await db.execute(
            "INSERT OR IGNORE INTO UserHostPermissions (user_id, host_id) VALUES (?,?)",
            (user_id, hid),
        )
    await db.commit()
    return {"ok": True, "host_ids": host_ids}


@router.get("/{user_id}/hosts")
async def get_host_permissions(
    user_id: int,
    actor: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    if not actor.is_admin and actor.id != user_id:
        raise HTTPException(403, "Kein Zugriff")
    async with db.execute(
        """SELECT h.id, h.hostname, h.ip, h.os_type
           FROM UserHostPermissions uhp
           JOIN Hosts h ON h.id = uhp.host_id
           WHERE uhp.user_id = ?""",
        (user_id,),
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]
