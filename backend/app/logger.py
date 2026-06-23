"""
Structured logging setup for AutoPatch Manager
- JSON output via python-json-logger
- Optional structlog integration
- Exposes `get_logger(name)` and `reconfigure_syslog(host, port, protocol)` helpers
"""

import logging
import socket
from logging.handlers import SysLogHandler

from pythonjsonlogger import jsonlogger

try:
    import structlog

    _HAS_STRUCTLOG = True
except Exception:  # pragma: no cover
    _HAS_STRUCTLOG = False

_JSON_FMT = "%(asctime)s %(levelname)s %(name)s %(message)s"


def reconfigure_syslog(host: str, port: int = 514, protocol: str = "udp") -> None:
    """Hot-swap the SysLogHandler at runtime (called on startup and when settings change)."""
    root = logging.getLogger()
    fmt = jsonlogger.JsonFormatter(_JSON_FMT)

    # Remove any existing SysLogHandlers
    for h in list(root.handlers):
        if isinstance(h, SysLogHandler):
            root.removeHandler(h)
            try:
                h.close()
            except Exception:
                pass

    if not host:
        return

    socktype = socket.SOCK_DGRAM if protocol.lower() == "udp" else socket.SOCK_STREAM
    try:
        sys_handler = SysLogHandler(address=(host, int(port)), socktype=socktype)
        sys_handler.setFormatter(fmt)
        root.addHandler(sys_handler)
        root.info("RSyslog handler configured: %s:%s (%s)", host, port, protocol)
    except Exception as exc:
        root.warning("Failed to configure SysLogHandler for host=%s: %s", host, exc)


def configure_logging():
    """Configure root logger for JSON output and optional structlog."""
    from app.config import config  # late import avoids circular dependency at module load

    root = logging.getLogger()
    if root.handlers:
        return

    handler = logging.StreamHandler()
    handler.setFormatter(jsonlogger.JsonFormatter(_JSON_FMT))
    root.setLevel(config.log_level)
    root.addHandler(handler)

    # Apply env-var rsyslog config (may be overridden later by DB settings)
    if config.rsyslog_host:
        reconfigure_syslog(config.rsyslog_host, config.rsyslog_port, config.rsyslog_protocol)

    if _HAS_STRUCTLOG:
        structlog.configure(
            processors=[
                structlog.processors.TimeStamper(fmt="iso"),
                structlog.stdlib.add_log_level,
                structlog.processors.StackInfoRenderer(),
                structlog.processors.format_exc_info,
                structlog.processors.JSONRenderer(),
            ],
            logger_factory=structlog.stdlib.LoggerFactory(),
            wrapper_class=structlog.stdlib.BoundLogger,
            cache_logger_on_first_use=True,
        )


async def apply_db_rsyslog_settings() -> None:
    """Read rsyslog settings from DB and apply. DB values override env vars.
    Called at startup after init_db() so the DB is guaranteed to exist."""
    import pathlib

    import aiosqlite

    from app.config import config as app_config

    db_path = str(pathlib.Path(app_config.data_dir) / "autopatch.db")
    try:
        async with aiosqlite.connect(db_path) as db:
            async with db.execute(
                "SELECT key, value FROM Settings" " WHERE key IN ('rsyslog_host','rsyslog_port','rsyslog_protocol')"
            ) as cur:
                rows = await cur.fetchall()
        s = {r[0]: r[1] for r in rows}
        host = s.get("rsyslog_host", "")
        port = int(s.get("rsyslog_port", "514") or 514)
        protocol = s.get("rsyslog_protocol", "udp") or "udp"
        # Always call reconfigure so DB wins over env-var-only setup
        reconfigure_syslog(host, port, protocol)
    except Exception:
        pass  # DB not ready / table missing — env-var config stays active


def get_logger(name: str = None):
    """Return a configured logger (structlog if available)."""
    configure_logging()
    if _HAS_STRUCTLOG:
        return structlog.get_logger(name)
    return logging.getLogger(name)


__all__ = ["configure_logging", "reconfigure_syslog", "apply_db_rsyslog_settings", "get_logger"]
