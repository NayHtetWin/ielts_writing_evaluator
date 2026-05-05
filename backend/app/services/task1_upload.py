import uuid
from pathlib import Path

from fastapi import HTTPException, status
from starlette.datastructures import UploadFile

_ALLOWED_MIME = frozenset({"image/jpeg", "image/png", "image/webp"})
_EXT_FOR_MIME = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def _normalize_extension(filename: str | None) -> str | None:
    if not filename:
        return None
    lower = filename.lower().strip()
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        if lower.endswith(ext):
            return ".jpg" if ext == ".jpeg" else ext
    return None


def _mime_from_extension(ext: str | None) -> str | None:
    if ext == ".jpg":
        return "image/jpeg"
    if ext == ".png":
        return "image/png"
    if ext == ".webp":
        return "image/webp"
    return None


def _effective_mime(declared: str | None, filename: str | None) -> str | None:
    if declared and declared in _ALLOWED_MIME:
        return declared
    ext = _normalize_extension(filename)
    return _mime_from_extension(ext)


async def read_upload_with_limit(upload: UploadFile, max_bytes: int) -> tuple[bytes, str]:
    """Returns (raw bytes, validated MIME type)."""
    mime = _effective_mime(upload.content_type, upload.filename)
    if mime is None or mime not in _ALLOWED_MIME:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Image must be JPEG, PNG, or WebP.",
        )
    total = 0
    chunks: list[bytes] = []
    while True:
        chunk = await upload.read(64 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Image exceeds maximum allowed size.",
            )
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Empty image file.",
        )
    return data, mime


def save_task1_file(data: bytes, mime: str, upload_root: Path) -> str:
    """Persist file and return public URL path (e.g. /static/task1/<name>.jpg)."""
    ext = _EXT_FOR_MIME[mime]
    name = f"{uuid.uuid4().hex}{ext}"
    upload_root.mkdir(parents=True, exist_ok=True)
    path = upload_root / name
    path.write_bytes(data)
    return f"/static/task1/{name}"
