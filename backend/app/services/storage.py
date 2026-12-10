import os
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.config import get_settings
from app.errors import AppError


def _detect_ext(head: bytes) -> str | None:
    """Check real file signature, not the client-supplied filename/content-type."""
    if head.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    return None


def save_image(upload: UploadFile) -> str:
    s = get_settings()
    max_bytes = s.max_upload_mb * 1024 * 1024
    data = upload.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise AppError(413, f"Image too large (max {s.max_upload_mb} MB).")
    ext = _detect_ext(data[:12])
    if ext is None:
        raise AppError(422, "Only JPG, PNG or WEBP images are allowed.")
    os.makedirs(s.upload_dir, exist_ok=True)
    name = f"{uuid.uuid4().hex}{ext}"  # random name: no path traversal, no overwrite
    Path(s.upload_dir, name).write_bytes(data)
    return name


def delete_image(name: str | None) -> None:
    if name:
        Path(get_settings().upload_dir, name).unlink(missing_ok=True)
