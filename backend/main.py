import asyncio
import pathlib

from fastapi import (
    FastAPI,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import (
    get_redoc_html,
    get_swagger_ui_html,
)
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.exceptions import (
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.log_buffer import install as install_log_buffer
from app.logger import (
    apply_db_rsyslog_settings,
    configure_logging,
)
from app.monitoring import router as monitoring_router
from app.monitoring import setup_monitoring
from app.rate_limiter import setup_rate_limiter
from broadcast import manager
from database import init_db
from routers import ansible_files as ansible_files_router
from routers import auditlog as auditlog_router
from routers import auth as auth_router
from routers import compliance as compliance_router
from routers import cve as cve_router
from routers import facts as facts_router
from routers import hosts
from routers import inventory_sync as inventory_sync_router
from routers import jobs
from routers import maintenance as maintenance_router
from routers import manuals as manuals_router
from routers import notifications as notifications_router
from routers import playbooks as playbooks_router
from routers import reports
from routers import rollouts as rollouts_router
from routers import scheduler as scheduler_router
from routers import search as search_router
from routers import settings as settings_router
from routers import sshkeys as sshkeys_router
from routers import syslogs as syslogs_router
from routers import terminal as terminal_router
from routers import users as users_router
from routers import lynis as lynis_router

_swagger_static = pathlib.Path(__file__).parent / "static" / "swagger"
_LOCAL = _swagger_static.exists()
_SWAGGER_JS = (
    "/api/swagger-static/swagger-ui-bundle.js"
    if _LOCAL
    else "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14/swagger-ui-bundle.js"
)
_SWAGGER_CSS = (
    "/api/swagger-static/swagger-ui.css"
    if _LOCAL
    else "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14/swagger-ui.css"
)
_REDOC_JS = (
    "/api/swagger-static/redoc.standalone.js"
    if _LOCAL
    else "https://cdn.jsdelivr.net/npm/redoc@2.1.5/bundles/redoc.standalone.js"
)

app = FastAPI(
    title="AutoPatch Manager",
    description="Linux Patch Management — Debian / Ubuntu / SUSE",
    version="0.6.2",
    docs_url=None,
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

# configure structured logging ASAP
configure_logging()
install_log_buffer()

# configure rate-limiter (slowapi)
setup_rate_limiter(app)

# centralized exception handlers
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if _LOCAL:
    app.mount("/api/swagger-static", StaticFiles(directory=str(_swagger_static)), name="swagger-static")


@app.get("/api/docs", include_in_schema=False)
async def swagger_ui():
    return get_swagger_ui_html(
        openapi_url="/api/openapi.json",
        title="AutoPatch Manager – API Docs",
        swagger_js_url=_SWAGGER_JS,
        swagger_css_url=_SWAGGER_CSS,
    )


@app.get("/api/redoc", include_in_schema=False)
async def redoc_ui():
    return get_redoc_html(
        openapi_url="/api/openapi.json",
        title="AutoPatch Manager – ReDoc",
        redoc_js_url=_REDOC_JS,
    )


@app.on_event("startup")
async def startup():
    from app.config import config

    config.warn_if_insecure()
    init_db()
    await apply_db_rsyslog_settings()  # DB rsyslog settings override env vars

    # Cron-Scheduler als Background-Task starten
    from scheduler import (
        recalculate_all_next_runs,
        scheduler_loop,
    )

    recalculate_all_next_runs()
    asyncio.create_task(scheduler_loop())


_API = "/api"
app.include_router(auth_router.router, prefix=_API)
app.include_router(users_router.router, prefix=_API)
app.include_router(hosts.router, prefix=_API)
app.include_router(jobs.router, prefix=_API)
app.include_router(reports.router, prefix=_API)
app.include_router(settings_router.router, prefix=_API)
app.include_router(scheduler_router.router, prefix=_API)
app.include_router(notifications_router.router, prefix=_API)
app.include_router(sshkeys_router.router, prefix=_API)
app.include_router(auditlog_router.router, prefix=_API)
app.include_router(inventory_sync_router.router, prefix=_API)
app.include_router(playbooks_router.router, prefix=_API)
app.include_router(maintenance_router.router, prefix=_API)
app.include_router(facts_router.router, prefix=_API)
app.include_router(search_router.router, prefix=_API)
app.include_router(cve_router.router, prefix=_API)
app.include_router(compliance_router.router, prefix=_API)
app.include_router(rollouts_router.router, prefix=_API)
app.include_router(syslogs_router.router, prefix=_API)
app.include_router(ansible_files_router.router, prefix=_API)
app.include_router(lynis_router.router, prefix=_API)
app.include_router(manuals_router.router, prefix=_API)
app.include_router(terminal_router.router)  # WebSocket /ws/terminal/{host_id}


# monitoring router exposes /health and /health/db and /metrics (if available)
app.include_router(monitoring_router)
setup_monitoring(app)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await manager.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(ws)


_dist = pathlib.Path(__file__).parent.parent / "frontend" / "dist"
if _dist.exists():

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        target = (_dist / full_path).resolve()
        if not target.is_relative_to(_dist):
            raise HTTPException(404)
        if target.is_file():
            return FileResponse(str(target))
        # Only fall back to index.html for SPA routes (no file extension).
        # Paths with extensions that aren't real files get a proper 404
        # so the browser doesn't try to parse index.html as a font/image/etc.
        if not pathlib.Path(full_path).suffix:
            return FileResponse(str(_dist / "index.html"))
        raise HTTPException(404)
