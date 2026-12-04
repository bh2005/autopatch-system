"""Central application configuration via Pydantic Settings.

Priority (highest first):
  1. Environment variables
  2. .env file in backend/ or project root
  3. Default values

Usage:
    from app.config import config
    secret_key = config.secret_key
"""

import logging

from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)

_log = logging.getLogger(__name__)

_DEV_SENTINEL = "dev-change-me-set-SECRET_KEY-in-env"


class AppConfig(BaseSettings):
    # ── JWT ────────────────────────────────────────────────────────────────
    secret_key: str = _DEV_SENTINEL
    token_ttl_hours: int = 12

    # ── App ────────────────────────────────────────────────────────────────
    data_dir: str = "/app/data"
    log_level: str = "INFO"

    # ── LDAP bind password (sensitive — env/.env only, not stored in DB) ──
    ldap_bind_password: str = ""

    # ── Checkmk: Lese-Token für GET /api/cve/checkmk (sensitiv — env/.env only) ──
    checkmk_token: str = ""
    # CA-Bündel für den Abruf der CISA-KEV-Liste, falls ein Proxy TLS aufbricht (leer = Standard)
    kev_ca_file: str = ""

    # ── RSyslog ────────────────────────────────────────────────────────────
    rsyslog_host: str = ""
    rsyslog_port: int = 514
    rsyslog_protocol: str = "udp"

    # ── Sentry ─────────────────────────────────────────────────────────────
    sentry_dsn: str = ""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    def warn_if_insecure(self) -> None:
        if self.secret_key == _DEV_SENTINEL:
            _log.warning(
                "SECRET_KEY is not set — using insecure dev default. "
                "Set the SECRET_KEY environment variable before deploying to production!"
            )


config = AppConfig()
