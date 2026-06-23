import pathlib
import re

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
)

from deps import (
    CurrentUser,
    get_current_user,
    require_admin,
)

DOCS_DIR = pathlib.Path(__file__).parent.parent.parent / "docs"
MANUALS_DIR = pathlib.Path(__file__).parent.parent / "manuals"
MANUALS_DIR.mkdir(parents=True, exist_ok=True)

router = APIRouter(prefix="/manuals", tags=["manuals"])

_NAME_RE = re.compile(r"^[\w\-. ]+\.html?$", re.IGNORECASE)


def _safe(name: str) -> str:
    name = pathlib.Path(name).name
    if not _NAME_RE.match(name):
        raise HTTPException(400, "Ungültiger Dateiname (nur .html / .htm erlaubt)")
    return name


@router.get("")
async def list_manuals(_: CurrentUser = Depends(get_current_user)):
    items = []
    if DOCS_DIR.exists():
        for f in sorted(DOCS_DIR.glob("*.htm*"), key=lambda x: x.name.lower()):
            items.append({"name": f.name, "size": f.stat().st_size, "source": "docs"})
    for f in sorted(MANUALS_DIR.glob("*.htm*"), key=lambda x: x.name.lower()):
        items.append({"name": f.name, "size": f.stat().st_size, "source": "upload"})
    return items


@router.get("/{filename}/content")
async def get_manual_content(filename: str, _: CurrentUser = Depends(get_current_user)):
    name = _safe(filename)
    # docs/ takes precedence; fall back to manuals/
    for base in (DOCS_DIR, MANUALS_DIR):
        path = base / name
        if path.exists():
            return {"name": name, "content": path.read_text(encoding="utf-8", errors="replace")}
    raise HTTPException(404, "Handbuch nicht gefunden")


@router.post("", status_code=201)
async def upload_manual(
    file: UploadFile = File(...),
    _: CurrentUser = Depends(require_admin),
):
    name = _safe(file.filename or "manual.html")
    content = await file.read()
    (MANUALS_DIR / name).write_bytes(content)
    return {"name": name, "size": len(content)}


@router.delete("/{filename}", status_code=204)
async def delete_manual(filename: str, _: CurrentUser = Depends(require_admin)):
    name = _safe(filename)
    path = MANUALS_DIR / name
    if not path.exists():
        # block deletion of docs/-files with a clear message
        if (DOCS_DIR / name).exists():
            raise HTTPException(400, "Dateien aus docs/ können nicht über die API gelöscht werden")
        raise HTTPException(404, "Handbuch nicht gefunden")
    path.unlink()
