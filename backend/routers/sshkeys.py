"""SSH-Key Upload, Generierung, Anzeige und Konnektivitätstest."""

import asyncio
import os
import pathlib
import shlex
import subprocess

import asyncssh
from aiosqlite import Connection
from fastapi import (
    APIRouter,
    Body,
    Depends,
    File,
    HTTPException,
    UploadFile,
)
from fastapi.responses import PlainTextResponse

from audit import log_action
from database import get_db
from deps import (
    CurrentUser,
    require_admin,
)

router = APIRouter(prefix="/sshkeys", tags=["sshkeys"])

_MAX_KEY_SIZE = 16 * 1024  # 16 KB


def _key_path(db_val: str) -> pathlib.Path:
    return pathlib.Path(db_val or "/app/data/ansible_id_rsa")


async def _get_configured_path(db: Connection) -> pathlib.Path:
    async with db.execute("SELECT value FROM Settings WHERE key='ansible_ssh_key'") as cur:
        row = await cur.fetchone()
    return _key_path(row["value"] if row else "")


@router.get("/info")
async def key_info(
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    path = await _get_configured_path(db)
    exists = path.exists()
    pub_key = ""
    fingerprint = ""

    if exists:
        try:
            result = subprocess.run(
                ["ssh-keygen", "-y", "-f", str(path)],
                capture_output=True,
                text=True,
                timeout=5,
            )
            pub_key = result.stdout.strip()
        except Exception:
            pub_key = ""
        try:
            result = subprocess.run(
                ["ssh-keygen", "-l", "-f", str(path)],
                capture_output=True,
                text=True,
                timeout=5,
            )
            fingerprint = result.stdout.strip()
        except Exception:
            fingerprint = ""

    return {
        "path": str(path),
        "exists": exists,
        "public_key": pub_key,
        "fingerprint": fingerprint,
    }


@router.post("/upload")
async def upload_key(
    file: UploadFile = File(...),
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    content = await file.read(_MAX_KEY_SIZE + 1)
    if len(content) > _MAX_KEY_SIZE:
        raise HTTPException(400, "Datei zu groß (max 16 KB)")

    text = content.decode("utf-8", errors="replace")
    if "BEGIN" not in text or "PRIVATE KEY" not in text:
        raise HTTPException(400, "Keine gültige SSH-Private-Key-Datei")

    path = await _get_configured_path(db)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)

    # Berechtigungen setzen (chmod 600) — auf Linux notwendig für Ansible
    try:
        os.chmod(str(path), 0o600)
    except Exception:
        pass

    # Sofort Public Key extrahieren zur Bestätigung
    try:
        result = subprocess.run(
            ["ssh-keygen", "-y", "-f", str(path)],
            capture_output=True,
            text=True,
            timeout=5,
        )
        pub_key = result.stdout.strip()
    except Exception:
        pub_key = ""

    log_action(
        "ssh_key_upload", user_id=actor.id, username=actor.username, resource_type="sshkey", resource_id=str(path)
    )
    return {"ok": True, "path": str(path), "public_key": pub_key}


@router.delete("")
async def delete_key(
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    path = await _get_configured_path(db)
    if not path.exists():
        raise HTTPException(404, "Kein SSH-Key vorhanden")
    path.unlink()
    return {"ok": True}


@router.post("/generate")
async def generate_key(
    body: dict = Body(default={}),
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    """Erzeugt ein neues SSH-Schlüsselpaar (ed25519 oder rsa) auf dem Server."""
    key_type = body.get("key_type", "ed25519")
    if key_type not in ("ed25519", "rsa"):
        raise HTTPException(400, "key_type muss 'ed25519' oder 'rsa' sein")
    comment = body.get("comment", "autopatch@example.com")

    path = await _get_configured_path(db)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Bestehende Keys entfernen
    for p in (path, pathlib.Path(str(path) + ".pub")):
        if p.exists():
            p.unlink()

    cmd = ["ssh-keygen", "-t", key_type, "-f", str(path), "-N", "", "-C", comment]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await asyncio.wait_for(proc.communicate(), timeout=15)

    if proc.returncode != 0:
        raise HTTPException(500, f"ssh-keygen Fehler: {stderr.decode(errors='replace')}")

    try:
        os.chmod(str(path), 0o600)
    except Exception:
        pass

    pub_path = pathlib.Path(str(path) + ".pub")
    pub_key = pub_path.read_text().strip() if pub_path.exists() else ""

    try:
        fp = subprocess.run(
            ["ssh-keygen", "-l", "-f", str(path)],
            capture_output=True,
            text=True,
            timeout=5,
        )
        fingerprint = fp.stdout.strip()
    except Exception:
        fingerprint = ""

    log_action(
        "ssh_key_generate", user_id=actor.id, username=actor.username, resource_type="sshkey", detail=f"type={key_type}"
    )

    return {
        "ok": True,
        "path": str(path),
        "public_key": pub_key,
        "fingerprint": fingerprint,
        "exists": True,
    }


@router.get("/public-key")
async def download_public_key(
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    """Gibt den Public Key als herunterladbare Textdatei zurück."""
    path = await _get_configured_path(db)
    pub_path = pathlib.Path(str(path) + ".pub")

    if not pub_path.exists():
        raise HTTPException(404, "Kein Public Key vorhanden — Key zuerst generieren oder hochladen")

    return PlainTextResponse(
        content=pub_path.read_text(),
        headers={"Content-Disposition": 'attachment; filename="autopatch_id.pub"'},
    )


@router.post("/deploy")
async def deploy_key_to_host(
    body: dict,
    actor: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    """SSH Public Key per Passwort-Auth auf einen Host in authorized_keys einpflegen."""
    host_id = body.get("host_id")
    temp_user = (body.get("temp_user") or "").strip()
    temp_password = body.get("temp_password") or ""

    if not host_id:
        raise HTTPException(400, "host_id fehlt")
    if not temp_user:
        raise HTTPException(400, "temp_user fehlt")
    if not temp_password:
        raise HTTPException(400, "temp_password fehlt")

    path = await _get_configured_path(db)
    pub_path = pathlib.Path(str(path) + ".pub")
    if not pub_path.exists():
        raise HTTPException(400, "Kein Public Key vorhanden — zuerst einen SSH-Key generieren")
    pub_key = pub_path.read_text().strip()

    async with db.execute("SELECT hostname, ip, ssh_port FROM Hosts WHERE id=?", (host_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Host nicht gefunden")

    hostname = row["hostname"]
    ip = row["ip"]
    ssh_port = int(row["ssh_port"])

    # Idempotent: Key nur eintragen wenn noch nicht vorhanden
    deploy_cmd = (
        "mkdir -p ~/.ssh && chmod 700 ~/.ssh && "
        f"grep -qxF {shlex.quote(pub_key)} ~/.ssh/authorized_keys 2>/dev/null || "
        f"echo {shlex.quote(pub_key)} >> ~/.ssh/authorized_keys && "
        "chmod 600 ~/.ssh/authorized_keys"
    )

    try:
        async with asyncssh.connect(
            ip,
            port=ssh_port,
            username=temp_user,
            password=temp_password,
            client_keys=[],
            known_hosts=None,
        ) as conn:
            result = await asyncio.wait_for(conn.run(deploy_cmd, check=False), timeout=15)
    except asyncssh.PermissionDenied:
        raise HTTPException(403, "Zugriff verweigert — Benutzername oder Passwort falsch")
    except asyncssh.ConnectionLost:
        raise HTTPException(502, "SSH-Verbindung verloren")
    except (asyncssh.Error, OSError) as exc:
        raise HTTPException(502, f"SSH-Fehler: {exc}")
    except asyncio.TimeoutError:
        raise HTTPException(504, "Timeout beim SSH-Deploy")

    if result.returncode != 0:
        raise HTTPException(500, f"Befehl fehlgeschlagen: {result.stderr or result.stdout}")

    log_action(
        "ssh_key_deploy",
        user_id=actor.id,
        username=actor.username,
        resource_type="host",
        resource_id=str(host_id),
        detail=f"deployed to {hostname} ({ip}) as {temp_user}",
    )
    return {"ok": True, "hostname": hostname}


@router.post("/test")
async def test_connectivity(
    body: dict,  # {"host_ids": [1, 2]}  oder {"group": "production"}
    _: CurrentUser = Depends(require_admin),
    db: Connection = Depends(get_db),
):
    """Führt 'ansible ... -m ping' aus und gibt das Ergebnis zurück."""
    path = await _get_configured_path(db)
    inventory = ""
    async with db.execute("SELECT value FROM Settings WHERE key='ansible_inventory'") as cur:
        row = await cur.fetchone()
    inventory = row["value"] if row else "/app/ansible/inventory/hosts.yml"

    host_ids: list[int] = body.get("host_ids", [])
    if not host_ids:
        raise HTTPException(400, "host_ids fehlen")

    placeholders = ",".join("?" * len(host_ids))
    async with db.execute(f"SELECT hostname FROM Hosts WHERE id IN ({placeholders})", host_ids) as cur:
        hostnames = [r["hostname"] for r in await cur.fetchall()]

    if not hostnames:
        raise HTTPException(400, "Keine Hosts gefunden")

    limit = ",".join(hostnames)
    cmd = ["ansible", limit, "-i", inventory, "-m", "ping"]
    if path.exists():
        cmd += ["--private-key", str(path)]

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            env={**os.environ, "ANSIBLE_FORCE_COLOR": "0"},
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=30)
        return {
            "ok": proc.returncode == 0,
            "output": stdout.decode(errors="replace"),
            "hosts": hostnames,
        }
    except asyncio.TimeoutError:
        raise HTTPException(504, "Timeout beim Verbindungstest")
