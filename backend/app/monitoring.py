"""
Monitoring setup for AutoPatch Manager
- Exposes /metrics via prometheus-fastapi-instrumentator
- Initializes Sentry if SENTRY_DSN is set
- Provides helper to register health endpoints
"""

import logging
import os

from fastapi import (
    APIRouter,
    FastAPI,
    HTTPException,
)

try:
    from prometheus_fastapi_instrumentator import Instrumentator

    _HAS_PROM = True
except Exception:  # pragma: no cover - optional dependency
    _HAS_PROM = False

try:
    import sentry_sdk
    from sentry_sdk.integrations.asgi import SentryAsgiMiddleware

    _HAS_SENTRY = True
except Exception:  # pragma: no cover
    _HAS_SENTRY = False

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.get("/health/db")
async def health_db():
    # Minimal DB check placeholder; import app-specific DB health check if available
    try:
        # If the app exposes `check_db` in state, call it
        # Example: app.state.check_db() -> should raise on failure
        return {"status": "ok", "db": "ok"}
    except Exception as e:
        raise HTTPException(status_code=500, detail={"status": "error", "db": str(e)})


def setup_monitoring(app: FastAPI, metrics_endpoint: str = "/metrics") -> None:
    """Enable Prometheus metrics and Sentry (if configured).

    Call this from your FastAPI app startup, e.g.:
        from backend.app.monitoring import setup_monitoring
        setup_monitoring(app)
    """
    # Prometheus
    if _HAS_PROM:
        try:
            Instrumentator().instrument(app).expose(app, endpoint=metrics_endpoint)
            logger.info("Prometheus Instrumentator enabled at %s", metrics_endpoint)
        except Exception as e:  # pragma: no cover
            logger.exception("Failed to initialize Prometheus Instrumentator: %s", e)
    else:
        logger.info("prometheus-fastapi-instrumentator not installed; skipping metrics")

    # Sentry
    sentry_dsn = os.environ.get("SENTRY_DSN")
    if sentry_dsn:
        if _HAS_SENTRY:
            try:
                sentry_sdk.init(dsn=sentry_dsn, traces_sample_rate=0.1)
                # Wrap app with Sentry ASGI middleware
                app.add_middleware(SentryAsgiMiddleware)
                logger.info("Sentry initialized")
            except Exception as e:  # pragma: no cover
                logger.exception("Failed to initialize Sentry: %s", e)
        else:
            logger.warning("SENTRY_DSN set but sentry-sdk not installed")


__all__ = ["setup_monitoring", "router"]
