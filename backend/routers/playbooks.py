"""Playbook-Manager — Ansible-Playbooks verwalten und ausführen."""

import asyncio
import json
import pathlib
import sqlite3
import tempfile
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)
from pydantic import BaseModel

from database import (
    DB_PATH,
    get_db,
)
from deps import (
    CurrentUser,
    require_admin,
)

router = APIRouter(prefix="/playbooks", tags=["playbooks"])


class PlaybookIn(BaseModel):
    name: str
    description: Optional[str] = None
    content: str
    tags: Optional[str] = None


class PlaybookPatch(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    content: Optional[str] = None
    tags: Optional[str] = None


class RunRequest(BaseModel):
    target_type: str
    target_value: Optional[str] = None
    dry_run: bool = False
    extra_vars: Optional[dict] = None


@router.get("")
async def list_all(db=Depends(get_db), _=Depends(require_admin)):
    async with db.execute("SELECT id,name,description,tags,created_at,updated_at FROM Playbooks ORDER BY name") as cur:
        return [dict(r) for r in await cur.fetchall()]


@router.get("/{pb_id}")
async def get_one(pb_id: int, db=Depends(get_db), _=Depends(require_admin)):
    async with db.execute("SELECT * FROM Playbooks WHERE id=?", (pb_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Playbook nicht gefunden")
    return dict(row)


@router.post("", status_code=201)
async def create(body: PlaybookIn, actor: CurrentUser = Depends(require_admin), db=Depends(get_db)):
    try:
        await db.execute(
            "INSERT INTO Playbooks (name,description,content,tags,created_by) VALUES (?,?,?,?,?)",
            (body.name, body.description, body.content, body.tags, actor.id),
        )
        await db.commit()
    except Exception as exc:
        if "UNIQUE" in str(exc):
            raise HTTPException(409, f"Playbook mit dem Namen '{body.name}' existiert bereits")
        raise
    async with db.execute("SELECT last_insert_rowid() AS id") as cur:
        return {"id": (await cur.fetchone())["id"]}


@router.put("/{pb_id}")
async def update(pb_id: int, body: PlaybookPatch, _=Depends(require_admin), db=Depends(get_db)):
    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    if not fields:
        raise HTTPException(400, "Keine Felder angegeben")
    sets = ", ".join(f"{k}=?" for k in fields)
    sets += ", updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')"
    await db.execute(f"UPDATE Playbooks SET {sets} WHERE id=?", (*fields.values(), pb_id))
    await db.commit()
    return {"ok": True}


@router.delete("/{pb_id}", status_code=204)
async def delete(pb_id: int, _=Depends(require_admin), db=Depends(get_db)):
    await db.execute("DELETE FROM Playbooks WHERE id=?", (pb_id,))
    await db.commit()


@router.post("/{pb_id}/lint")
async def lint(pb_id: int, _=Depends(require_admin), db=Depends(get_db)):
    async with db.execute("SELECT content FROM Playbooks WHERE id=?", (pb_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Playbook nicht gefunden")

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False, prefix="lint_") as f:
        f.write(row["content"])
        tmp = pathlib.Path(f.name)

    try:
        proc = await asyncio.create_subprocess_exec(
            "ansible-lint",
            str(tmp),
            "--nocolor",
            "-p",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        try:
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=30)
        except asyncio.TimeoutError:
            proc.kill()
            return {"ok": False, "rc": -1, "output": "Timeout nach 30 s"}
        output = stdout.decode(errors="replace")
        return {"ok": proc.returncode == 0, "rc": proc.returncode, "output": output}
    except FileNotFoundError:
        return {"ok": False, "rc": -1, "output": "ansible-lint nicht gefunden (pip install ansible-lint)"}
    finally:
        tmp.unlink(missing_ok=True)


@router.post("/{pb_id}/run", status_code=202)
async def run(
    pb_id: int,
    body: RunRequest,
    actor: CurrentUser = Depends(require_admin),
    db=Depends(get_db),
):
    async with db.execute("SELECT * FROM Playbooks WHERE id=?", (pb_id,)) as cur:
        pb = await cur.fetchone()
    if not pb:
        raise HTTPException(404, "Playbook nicht gefunden")

    hosts = await _resolve_hosts(body.target_type, body.target_value, db)
    if not hosts:
        raise HTTPException(400, "Keine passenden Hosts gefunden")

    await db.execute(
        "INSERT INTO PatchJobs (name,target_type,target_value,triggered_by) VALUES (?,?,?,?)",
        (f"[Playbook] {pb['name']}", body.target_type, body.target_value or "", f"playbook:{actor.username}"),
    )
    await db.commit()
    async with db.execute("SELECT last_insert_rowid() AS id") as cur:
        job_id = (await cur.fetchone())["id"]

    for h in hosts:
        await db.execute("INSERT INTO PatchResults (job_id,host_id) VALUES (?,?)", (job_id, h["id"]))
    await db.commit()

    asyncio.create_task(_exec(job_id, dict(pb), hosts, body.dry_run, body.extra_vars or {}))
    return {"job_id": job_id}


async def _resolve_hosts(target_type: str, target_value: str | None, db) -> list[dict]:
    if target_type == "all":
        async with db.execute("SELECT * FROM Hosts WHERE enabled=1") as cur:
            rows = await cur.fetchall()
    elif target_type == "group":
        async with db.execute("SELECT * FROM Hosts WHERE enabled=1 AND group_name=?", (target_value,)) as cur:
            rows = await cur.fetchall()
    else:
        async with db.execute("SELECT * FROM Hosts WHERE enabled=1 AND id=?", (int(target_value),)) as cur:
            rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def _exec(job_id: int, pb: dict, hosts: list[dict], dry_run: bool, extra_vars: dict):
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row

    def setting(key):
        r = conn.execute("SELECT value FROM Settings WHERE key=?", (key,)).fetchone()
        return r[0] if r else ""

    inventory = setting("ansible_inventory")
    ssh_key = setting("ansible_ssh_key")

    conn.execute(
        "UPDATE PatchJobs SET status='running', started_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?",
        (job_id,),
    )
    conn.commit()

    pb_file = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False, prefix="autopatch_pb_") as f:
            f.write(pb["content"])
            pb_file = pathlib.Path(f.name)

        cmd = ["ansible-playbook", str(pb_file), "-i", inventory]
        if ssh_key and pathlib.Path(ssh_key).exists():
            cmd += ["--private-key", ssh_key]
        if dry_run:
            cmd += ["--check"]
        if hosts:
            cmd += ["--limit", ",".join(h["hostname"] for h in hosts)]
        if extra_vars:
            cmd += ["--extra-vars", json.dumps(extra_vars)]

        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT
        )
        stdout, _ = await proc.communicate()
        output = stdout.decode(errors="replace")
        status = "success" if proc.returncode == 0 else "failed"
    except Exception as e:
        output = str(e)
        status = "failed"
    finally:
        if pb_file:
            pb_file.unlink(missing_ok=True)

    conn.execute(
        "UPDATE PatchJobs SET status=?, finished_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?",
        (status, job_id),
    )
    for h in hosts:
        conn.execute(
            "UPDATE PatchResults SET status=?, ansible_log=?, finished_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')"
            " WHERE job_id=? AND host_id=?",
            (status, output, job_id, h["id"]),
        )
    conn.commit()
    conn.close()
