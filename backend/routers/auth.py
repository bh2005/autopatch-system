from aiosqlite import Connection
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from pydantic import BaseModel

from app.config import config
from app.ldap_auth import LDAPResult
from app.ldap_auth import authenticate as ldap_authenticate
from app.rate_limiter import (
    is_locked,
    limiter,
    register_failed,
    reset_attempts,
)
from audit import log_action
from auth import (
    create_token,
    hash_password,
    verify_password,
)
from database import get_db
from deps import (
    CurrentUser,
    get_current_user,
)
from schemas import ChangePasswordRequest

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


async def _load_ldap_settings(db: Connection) -> dict:
    async with db.execute("SELECT key, value FROM Settings WHERE key LIKE 'ldap_%'") as cur:
        rows = await cur.fetchall()
    settings = {r["key"]: r["value"] for r in rows}
    settings["ldap_bind_password"] = config.ldap_bind_password
    return settings


async def _upsert_ldap_user(db: Connection, ldap_user: dict) -> int:
    """Insert or update an LDAP-sourced user; return the local user id."""
    async with db.execute("SELECT id, role FROM Users WHERE username = ?", (ldap_user["username"],)) as cur:
        existing = await cur.fetchone()

    if existing:
        await db.execute(
            "UPDATE Users SET full_name=?, role=?, auth_source='ldap' WHERE id=?",
            (ldap_user["full_name"], ldap_user["role"], existing["id"]),
        )
        await db.commit()
        return existing["id"]

    await db.execute(
        "INSERT INTO Users (username, full_name, password_hash, role, auth_source) " "VALUES (?, ?, ?, ?, 'ldap')",
        (ldap_user["username"], ldap_user["full_name"], hash_password(""), ldap_user["role"]),
    )
    await db.commit()
    async with db.execute("SELECT id FROM Users WHERE username = ?", (ldap_user["username"],)) as cur:
        row = await cur.fetchone()
    return row["id"]


@router.post("/login")
@limiter.limit("5/5minutes")
async def login(request: Request, body: LoginRequest, db: Connection = Depends(get_db)):
    # Account lockout check (process-local)
    if is_locked(body.username):
        log_action("login_locked", username=body.username, detail="Account locked due to failed attempts")
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account für 15 Minuten gesperrt")

    # ── LDAP authentication (optional) ────────────────────────────────────────
    ldap_settings = await _load_ldap_settings(db)
    ldap_result, ldap_user = ldap_authenticate(body.username, body.password, ldap_settings)

    if ldap_result == LDAPResult.SUCCESS:
        user_id = await _upsert_ldap_user(db, ldap_user)
        reset_attempts(body.username)
        token = create_token(user_id, ldap_user["username"], ldap_user["role"])
        log_action(
            "login", user_id=user_id, username=ldap_user["username"], detail=f"role={ldap_user['role']} source=ldap"
        )
        return {"access_token": token, "token_type": "bearer", "role": ldap_user["role"]}

    if ldap_result == LDAPResult.WRONG_PASSWORD:
        register_failed(body.username)
        log_action("login_failed", username=body.username, detail="LDAP: wrong password")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Ungültige Zugangsdaten")

    # DISABLED / NOT_FOUND / UNAVAILABLE → fall through to local auth
    # ── Local authentication ───────────────────────────────────────────────────
    async with db.execute(
        "SELECT id, username, role, password_hash, enabled FROM Users WHERE username = ?",
        (body.username,),
    ) as cur:
        user = await cur.fetchone()

    if not user or not verify_password(body.password, user["password_hash"]):
        register_failed(body.username)
        log_action("login_failed", username=body.username, detail="Ungültige Zugangsdaten")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Ungültige Zugangsdaten")
    if not user["enabled"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account deaktiviert")

    reset_attempts(body.username)

    token = create_token(user["id"], user["username"], user["role"])
    log_action("login", user_id=user["id"], username=user["username"], detail=f"role={user['role']}")
    return {"access_token": token, "token_type": "bearer", "role": user["role"]}


@router.get("/me")
async def me(user: CurrentUser = Depends(get_current_user)):
    return {"id": user.id, "username": user.username, "role": user.role}


@router.post("/change-password")
async def change_password(
    body: ChangePasswordRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT password_hash FROM Users WHERE id=?", (user.id,)) as cur:
        row = await cur.fetchone()
    if not row or not verify_password(body.old_password, row["password_hash"]):
        raise HTTPException(400, "Aktuelles Passwort falsch")
    await db.execute("UPDATE Users SET password_hash=? WHERE id=?", (hash_password(body.new_password), user.id))
    await db.commit()
    return {"ok": True}
