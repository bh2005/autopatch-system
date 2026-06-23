import os
import time
from typing import Dict

from fastapi import Request
from slowapi import (
    Limiter,
    _rate_limit_exceeded_handler,
)
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

# Use RATELIMIT_DISABLED=1 (not RATELIMIT_ENABLED) to avoid conflict with
# slowapi's own RATELIMIT_ENABLED config key (which it reads as a raw string,
# so "false" would be truthy and keep the limiter enabled).
_ENABLED = os.getenv("RATELIMIT_DISABLED", "0").lower() not in ("1", "true", "yes")

# Global limiter (default: per-IP)
limiter = Limiter(key_func=get_remote_address, enabled=_ENABLED)


# Account lockout (in-memory, process-local)
_failed: Dict[str, Dict[str, int]] = {}
LOCKOUT_THRESHOLD = 5
LOCKOUT_PERIOD_SECONDS = 15 * 60


def setup_rate_limiter(app):
    """Attach limiter, middleware and exception handler to the FastAPI app."""
    app.state.limiter = limiter
    if _ENABLED:
        app.add_middleware(SlowAPIMiddleware)
        app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


def _now() -> int:
    return int(time.time())


def is_locked(username: str) -> bool:
    entry = _failed.get(username)
    if not entry:
        return False
    until = entry.get("locked_until", 0)
    if not until:
        # Failed attempts tracked but lockout not yet triggered
        return False
    if until > _now():
        return True
    # Lockout expired → reset counter
    _failed.pop(username, None)
    return False


def register_failed(username: str) -> None:
    entry = _failed.setdefault(username, {"count": 0, "locked_until": 0})
    entry["count"] += 1
    if entry["count"] >= LOCKOUT_THRESHOLD:
        entry["locked_until"] = _now() + LOCKOUT_PERIOD_SECONDS


def reset_attempts(username: str) -> None:
    _failed.pop(username, None)


def get_user_key(request: Request):
    """Key function that prefers authenticated user id (from Bearer token), falls back to IP."""
    # try Authorization header -> Bearer <token>
    auth = request.headers.get("authorization", "")
    if auth.startswith("Bearer "):
        token = auth.split(" ", 1)[1]
        try:
            # local import to avoid circular imports on startup
            from auth import decode_token

            data = decode_token(token)
            sub = data.get("sub")
            if sub:
                return f"user:{sub}"
        except Exception:
            pass
    return get_remote_address(request)
