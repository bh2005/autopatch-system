import sqlite3

from jose import jwt
from passlib.context import CryptContext

from app.config import config
from database import DB_PATH

ALGORITHM = "HS256"

pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain: str) -> str:
    return pwd_ctx.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_ctx.verify(plain, hashed)


def create_token(user_id: int, username: str, role: str) -> str:
    from datetime import (
        datetime,
        timedelta,
        timezone,
    )

    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=config.token_ttl_hours),
    }
    return jwt.encode(payload, config.secret_key, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    return jwt.decode(token, config.secret_key, algorithms=[ALGORITHM])


def ensure_default_admin():
    """Legt den Admin-User an, falls die Users-Tabelle leer ist."""
    conn = sqlite3.connect(str(DB_PATH))
    try:
        row = conn.execute("SELECT COUNT(*) FROM Users").fetchone()
        if row[0] == 0:
            conn.execute(
                "INSERT INTO Users (username, full_name, password_hash, role) VALUES (?,?,?,?)",
                ("admin", "Administrator", hash_password("admin"), "admin"),
            )
            conn.commit()
    finally:
        conn.close()
