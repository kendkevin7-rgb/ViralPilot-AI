import os
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import AdAsset, AdAssetKind

IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
VIDEO_TYPES = {
    "video/mp4": ".mp4",
    "video/webm": ".webm",
    "video/quicktime": ".mov",
}
ALLOWED_TYPES = {**IMAGE_TYPES, **VIDEO_TYPES}


def uploads_root() -> Path:
    return Path(get_settings().upload_dir).resolve()


def _safe_name(filename: str | None) -> str:
    cleaned = os.path.basename((filename or "asset").replace("\\", "/")).strip()
    return cleaned[:255] or "asset"


def save_project_asset(
    organization_id: str, project_id: str, upload: UploadFile
) -> tuple[str, str, int, AdAssetKind]:
    settings = get_settings()
    content_type = (upload.content_type or "").lower().split(";")[0].strip()
    extension = ALLOWED_TYPES.get(content_type)
    if extension is None:
        raise AppError(
            415,
            "unsupported_media_type",
            "Upload a JPEG, PNG, WebP image or an MP4, WebM or MOV video.",
        )

    kind = AdAssetKind.IMAGE if content_type in IMAGE_TYPES else AdAssetKind.VIDEO
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    relative_dir = Path(organization_id) / project_id
    absolute_dir = uploads_root() / relative_dir
    absolute_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{extension}"
    relative_path = str(relative_dir / stored_name)
    absolute_path = uploads_root() / relative_path

    size = 0
    try:
        with absolute_path.open("wb") as handle:
            while True:
                chunk = upload.file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    raise AppError(
                        413,
                        "file_too_large",
                        f"Files must be {settings.max_upload_size_mb} MB or smaller.",
                    )
                handle.write(chunk)
    except Exception:
        absolute_path.unlink(missing_ok=True)
        raise
    finally:
        upload.file.close()

    if size == 0:
        absolute_path.unlink(missing_ok=True)
        raise AppError(422, "empty_file", "The uploaded file is empty.")

    return _safe_name(upload.filename), relative_path, size, kind


def resolve_asset_path(asset: AdAsset) -> Path:
    root = uploads_root()
    candidate = (root / asset.stored_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise AppError(404, "asset_not_found", "Asset file not found.") from exc
    if not candidate.is_file():
        raise AppError(404, "asset_not_found", "Asset file not found.")
    return candidate


def delete_asset_file(asset: AdAsset) -> None:
    try:
        path = resolve_asset_path(asset)
    except AppError:
        return
    path.unlink(missing_ok=True)


def delete_stored_path(relative_path: str) -> None:
    root = uploads_root()
    candidate = (root / relative_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return
    candidate.unlink(missing_ok=True)


__all__ = [
    "ALLOWED_TYPES",
    "IMAGE_TYPES",
    "VIDEO_TYPES",
    "delete_asset_file",
    "delete_stored_path",
    "resolve_asset_path",
    "save_project_asset",
    "uploads_root",
]
