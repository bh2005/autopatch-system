"""Lesen und Schreiben von Ansible-Dateien auf dem Dateisystem.

Nur Dateien innerhalb von ANSIBLE_DIR sind zugänglich (Path-Traversal-Schutz).
"""

import os
import pathlib
from datetime import (
    datetime,
    timezone,
)

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)
from pydantic import BaseModel

from deps import require_admin

_ANSIBLE_DIR = pathlib.Path(os.environ.get("ANSIBLE_DIR", "/app/ansible")).resolve()

_ALLOWED_EXTENSIONS = {".yml", ".yaml", ".cfg", ".ini", ".j2"}

router = APIRouter(prefix="/ansible-files", tags=["ansible-files"])


def _safe_path(rel: str) -> pathlib.Path:
    """Löst rel relativ zu ANSIBLE_DIR auf und stellt sicher, dass es innerhalb liegt."""
    try:
        target = (_ANSIBLE_DIR / rel).resolve()
    except Exception:
        raise HTTPException(400, "Ungültiger Pfad")
    if not target.is_relative_to(_ANSIBLE_DIR):
        raise HTTPException(403, "Zugriff verweigert")
    return target


def _file_entry(path: pathlib.Path) -> dict:
    rel = path.relative_to(_ANSIBLE_DIR).as_posix()
    stat = path.stat()
    return {
        "path": rel,
        "name": path.name,
        "size": stat.st_size,
        "modified": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


@router.get("")
def list_files(_=Depends(require_admin)):
    """Listet alle Ansible-Dateien gruppiert nach Kategorie."""
    if not _ANSIBLE_DIR.exists():
        return {"playbooks": [], "roles": [], "inventory": [], "other": []}

    categories: dict[str, list] = {"playbooks": [], "roles": [], "inventory": [], "other": []}

    for p in sorted(_ANSIBLE_DIR.rglob("*")):
        if not p.is_file():
            continue
        if p.suffix not in _ALLOWED_EXTENSIONS:
            continue
        rel = p.relative_to(_ANSIBLE_DIR)
        parts = rel.parts
        if parts[0] == "playbooks":
            categories["playbooks"].append(_file_entry(p))
        elif parts[0] == "roles":
            categories["roles"].append(_file_entry(p))
        elif parts[0] == "inventory":
            categories["inventory"].append(_file_entry(p))
        else:
            categories["other"].append(_file_entry(p))

    return categories


@router.get("/content")
def read_file(path: str = Query(..., min_length=1), _=Depends(require_admin)):
    """Gibt den Inhalt einer Ansible-Datei zurück."""
    target = _safe_path(path)
    if not target.exists() or not target.is_file():
        raise HTTPException(404, "Datei nicht gefunden")
    try:
        content = target.read_text(encoding="utf-8")
    except Exception as exc:
        raise HTTPException(500, f"Lesefehler: {exc}")
    return {"path": path, "content": content}


class WriteBody(BaseModel):
    content: str


@router.put("/content")
def write_file(path: str = Query(..., min_length=1), body: WriteBody = ..., _=Depends(require_admin)):
    """Überschreibt den Inhalt einer bestehenden Ansible-Datei."""
    target = _safe_path(path)
    if not target.exists() or not target.is_file():
        raise HTTPException(404, "Datei nicht gefunden — neue Dateien können nur über das Dateisystem angelegt werden")
    if target.suffix not in _ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Dateityp nicht erlaubt")
    try:
        target.write_text(body.content, encoding="utf-8")
    except Exception as exc:
        raise HTTPException(500, f"Schreibfehler: {exc}")
    return {"ok": True, "path": path}
