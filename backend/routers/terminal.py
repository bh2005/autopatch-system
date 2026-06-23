"""WebSocket-basiertes SSH-Terminal — verbindet xterm.js im Browser mit Remote-Servern."""

import asyncio
import json
import pathlib
import sqlite3

import asyncssh
from fastapi import (
    APIRouter,
    Query,
    WebSocket,
    WebSocketDisconnect,
)

from auth import decode_token
from database import DB_PATH

router = APIRouter(tags=["terminal"])


def _db():
    return sqlite3.connect(str(DB_PATH), check_same_thread=False)


def _setting(conn: sqlite3.Connection, key: str) -> str:
    row = conn.execute("SELECT value FROM Settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else ""


@router.websocket("/ws/terminal/{host_id}")
async def terminal_ws(
    ws: WebSocket,
    host_id: int,
    token: str = Query(..., description="JWT-Token zur Authentifizierung"),
):
    """
    SSH-Terminal über WebSocket.

    Protokoll (Client → Server):
      - Binäre Frames: rohe Terminal-Eingabe (wird 1:1 an SSH stdin weitergeleitet)
      - Text-Frame JSON: {"type": "resize", "cols": 220, "rows": 50}

    Protokoll (Server → Client):
      - Binäre Frames: rohe Terminal-Ausgabe (SSH stdout)
    """
    # ── JWT-Authentifizierung ──────────────────────────────────────────────────
    try:
        payload = decode_token(token)
        role = payload.get("role", "")
    except Exception:
        await ws.close(code=4001, reason="Unauthorized")
        return

    if role != "admin":
        await ws.close(code=4003, reason="Nur Administratoren dürfen das Terminal nutzen")
        return

    # ── Host laden ────────────────────────────────────────────────────────────
    conn = _db()
    row = conn.execute(
        "SELECT hostname, ip, ssh_user, ssh_port FROM Hosts WHERE id=? AND enabled=1",
        (host_id,),
    ).fetchone()
    ssh_key_path = _setting(conn, "ansible_ssh_key")
    conn.close()

    if not row:
        await ws.close(code=4004, reason="Host nicht gefunden oder deaktiviert")
        return

    hostname, ip, ssh_user, ssh_port = row

    await ws.accept()

    # Begrüßungstext
    banner = (
        f"\r\033[36m╔══ AutoPatch Terminal ═══════════════════════════════╗\r\n"
        f"║  Host : {hostname:<44}║\r\n"
        f"║  IP   : {ip:<44}║\r\n"
        f"║  User : {ssh_user:<44}║\r\n"
        f"╚═════════════════════════════════════════════════════╝\033[0m\r\n"
    )
    await ws.send_bytes(banner.encode())

    # ── SSH-Verbindung + PTY ──────────────────────────────────────────────────
    client_keys = [ssh_key_path] if ssh_key_path and pathlib.Path(ssh_key_path).exists() else []

    try:
        async with asyncssh.connect(
            ip,
            port=int(ssh_port),
            username=ssh_user,
            client_keys=client_keys,
            known_hosts=None,
        ) as ssh_conn:

            async with ssh_conn.create_process(
                request_pty=True,
                term_type="xterm-256color",
                encoding=None,
                term_size=(220, 50),
            ) as process:

                async def ws_reader():
                    """WebSocket → SSH stdin — leitet Tastatureingaben weiter."""
                    try:
                        while True:
                            msg = await ws.receive()
                            if msg["type"] == "websocket.disconnect":
                                break
                            raw = msg.get("bytes") or (msg.get("text") or "").encode()
                            if not raw:
                                continue
                            # JSON-Kontrollnachrichten abfangen (Resize etc.)
                            if raw[:1] == b"{":
                                try:
                                    ctrl = json.loads(raw)
                                    if ctrl.get("type") == "resize":
                                        process.change_terminal_size(
                                            ctrl.get("cols", 80),
                                            ctrl.get("rows", 24),
                                        )
                                    continue
                                except Exception:
                                    pass
                            process.stdin.write(raw)
                    except (WebSocketDisconnect, Exception):
                        pass
                    finally:
                        try:
                            process.stdin.write_eof()
                        except Exception:
                            pass

                async def ssh_reader():
                    """SSH stdout → WebSocket — streamt Terminal-Ausgabe in den Browser."""
                    try:
                        while True:
                            data = await process.stdout.read(4096)
                            if not data:
                                break
                            await ws.send_bytes(data)
                    except Exception:
                        pass

                await asyncio.gather(ws_reader(), ssh_reader())

    except asyncssh.DisconnectError as e:
        _send_error(ws, f"Verbindung getrennt: {e}")
    except asyncssh.PermissionDenied:
        _send_error(ws, "Zugriff verweigert — SSH-Key prüfen")
    except asyncssh.ConnectionLost:
        _send_error(ws, "SSH-Verbindung verloren")
    except asyncssh.Error as e:
        _send_error(ws, f"SSH-Fehler: {e}")
    except Exception as e:
        _send_error(ws, f"Verbindungsfehler: {e}")
    finally:
        try:
            await ws.close()
        except Exception:
            pass


async def _send_error(ws: WebSocket, msg: str):
    try:
        await ws.send_bytes(f"\r\n\033[31m{msg}\033[0m\r\n".encode())
    except Exception:
        pass
