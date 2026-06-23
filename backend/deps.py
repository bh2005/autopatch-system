from fastapi import (
    Depends,
    HTTPException,
    Request,
    status,
)
from jose import JWTError

from auth import decode_token


class CurrentUser:
    def __init__(self, user_id: int, username: str, role: str):
        self.id = user_id
        self.username = username
        self.role = role

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_viewer(self) -> bool:
        return self.role == "viewer"

    @property
    def is_user(self) -> bool:
        return self.role == "user"


def get_current_user(request: Request) -> CurrentUser:
    """Extract and validate Bearer token from the Authorization header.
    Always raises 401 (never 422) so the frontend interceptor can handle it uniformly."""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Nicht authentifiziert")
    token = auth[len("Bearer ") :]
    try:
        data = decode_token(token)
        return CurrentUser(
            user_id=int(data["sub"]),
            username=data["username"],
            role=data["role"],
        )
    except (JWTError, KeyError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Ungültiger oder abgelaufener Token")


def require_admin(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Nur Admins haben Zugriff")
    return user


def require_not_viewer(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """Admin oder User dürfen schreiben; Viewer nicht."""
    if user.is_viewer:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Viewer-Accounts dürfen keine Aktionen auslösen")
    return user
