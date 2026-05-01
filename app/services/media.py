from __future__ import annotations

import os
from pathlib import Path
import secrets

from fastapi import HTTPException, UploadFile

from app.core.config import get_settings


ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif"}
ALLOWED_VIDEO_EXTENSIONS = {"mp4", "webm", "mov"}


def _file_ext(filename: str) -> str:
    parts = filename.rsplit(".", 1)
    if len(parts) != 2:
        return ""
    return parts[1].lower()


def _ensure_upload_dirs(base_dir: Path) -> None:
    (base_dir / "images").mkdir(parents=True, exist_ok=True)
    (base_dir / "videos").mkdir(parents=True, exist_ok=True)


async def save_upload_file(file: UploadFile) -> dict[str, str | int]:
    settings = get_settings()
    upload_root = Path(settings.app_upload_dir)
    _ensure_upload_dirs(upload_root)

    name = file.filename or "unknown.bin"
    ext = _file_ext(name)

    if ext in ALLOWED_IMAGE_EXTENSIONS:
        media_kind = "image"
    elif ext in ALLOWED_VIDEO_EXTENSIONS:
        media_kind = "video"
    else:
        raise HTTPException(status_code=400, detail="Unsupported media format")

    target_dir = upload_root / ("images" if media_kind == "image" else "videos")
    storage_name = f"{secrets.token_hex(16)}.{ext}"
    target_path = target_dir / storage_name

    max_size = settings.app_upload_max_mb * 1024 * 1024
    size = 0
    with target_path.open("wb") as fout:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > max_size:
                fout.close()
                target_path.unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail="File too large")
            fout.write(chunk)

    url = f"/uploads/{'images' if media_kind == 'image' else 'videos'}/{storage_name}"
    return {
        "url": url,
        "storage_name": storage_name,
        "file_size": size,
        "media_kind": media_kind,
        "file_ext": ext,
        "mime_type": file.content_type or "application/octet-stream",
        "original_name": name,
    }

