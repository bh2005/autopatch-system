import time
import urllib.request

from aiosqlite import Connection
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from audit import log_action
from database import get_db
from deps import (
    CurrentUser,
    require_admin,
)
from schemas import SettingUpdate

router = APIRouter(prefix="/settings", tags=["settings"])

_RSYSLOG_KEYS = {"rsyslog_host", "rsyslog_port", "rsyslog_protocol"}


@router.get("")
async def get_all(_: CurrentUser = Depends(require_admin), db: Connection = Depends(get_db)):
    async with db.execute("SELECT * FROM Settings") as cur:
        rows = await cur.fetchall()
    return {r["key"]: r["value"] for r in rows}


@router.put("/{key}")
async def update_setting(
    key: str,
    body: SettingUpdate,
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT key FROM Settings WHERE key=?", (key,)) as cur:
        if not await cur.fetchone():
            raise HTTPException(404, "Setting not found")
    await db.execute("UPDATE Settings SET value=? WHERE key=?", (body.value, key))
    await db.commit()
    log_action(
        "settings_change",
        user_id=actor.id,
        username=actor.username,
        resource_type="setting",
        resource_id=key,
        detail=f"value={body.value}",
    )

    if key == "max_parallel_hosts":
        from patch_runner import reset_semaphore

        reset_semaphore()

    if key in _RSYSLOG_KEYS:
        # Re-read all three rsyslog values and apply immediately
        async with db.execute(
            "SELECT key, value FROM Settings" " WHERE key IN ('rsyslog_host','rsyslog_port','rsyslog_protocol')"
        ) as cur:
            rows = await cur.fetchall()
        s = {r["key"]: r["value"] for r in rows}
        from app.logger import reconfigure_syslog

        reconfigure_syslog(
            s.get("rsyslog_host", ""),
            int(s.get("rsyslog_port", "514") or 514),
            s.get("rsyslog_protocol", "udp") or "udp",
        )

    return {"ok": True}


@router.post("/proxy/test")
async def test_proxy(
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    async with db.execute(
        "SELECT key, value FROM Settings WHERE key IN ('proxy_http','proxy_https','proxy_no_proxy')"
    ) as cur:
        rows = await cur.fetchall()
    s = {r["key"]: r["value"] for r in rows}

    proxy_http = s.get("proxy_http", "")
    proxy_https = s.get("proxy_https", "")

    if not proxy_http and not proxy_https:
        raise HTTPException(400, "Kein Proxy konfiguriert")

    proxies = {}
    if proxy_http:
        proxies["http"] = proxy_http
    if proxy_https:
        proxies["https"] = proxy_https

    test_url = "http://security.debian.org"
    try:
        handler = urllib.request.ProxyHandler(proxies)
        opener = urllib.request.build_opener(handler)
        t0 = time.monotonic()
        resp = opener.open(test_url, timeout=8)
        ms = round((time.monotonic() - t0) * 1000)
        resp.close()
        return {"ok": True, "ms": ms, "url": test_url}
    except Exception as e:
        return {"ok": False, "error": str(e), "url": test_url}
