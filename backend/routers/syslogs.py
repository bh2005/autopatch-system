"""System-Log-Viewer — gibt den In-Memory-Ringpuffer zurück."""

from fastapi import (
    APIRouter,
    Depends,
    Query,
)

from app.log_buffer import get_entries
from deps import require_admin

router = APIRouter(prefix="/syslogs", tags=["syslogs"])

_VALID_LEVELS = {"ALL", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


@router.get("")
async def list_logs(
    level: str = Query("ALL"),
    limit: int = Query(500, ge=1, le=2000),
    _=Depends(require_admin),
):
    lvl = level.upper() if level.upper() in _VALID_LEVELS else "ALL"
    return get_entries(level=lvl, limit=limit)
