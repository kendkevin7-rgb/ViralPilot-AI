import os
import uuid
from pathlib import Path
from urllib.parse import quote

from fastapi import UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import AdAsset, AdAssetKind
from app.services.storage import get_storage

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
    relative_dir = (Path(organization_id) / project_id).as_posix()
    stored_name = f"{uuid.uuid4().hex}{extension}"
    relative_path = f"{relative_dir}/{stored_name}"

    try:
        size = get_storage(settings).save(
            relative_path, upload.file, max_bytes, content_type
        )
    finally:
        upload.file.close()

    return _safe_name(upload.filename), relative_path, size, kind


def resolve_asset_path(asset: AdAsset) -> Path:
    storage = get_storage()
    path = getattr(storage, "path", None)
    if path is None:
        raise AppError(
            400,
            "asset_is_remote",
            "This asset is stored remotely; download it through the API.",
        )
    return path(asset.stored_path)


def asset_download_response(asset: AdAsset) -> Response:
    storage = get_storage()
    if storage.is_remote:
        chunks = storage.open_stream(asset.stored_path)
        disposition = (
            "inline; filename*=UTF-8''" + quote(asset.filename, safe="")
        )
        return StreamingResponse(
            chunks,
            media_type=asset.content_type,
            headers={"Content-Disposition": disposition},
        )
    return FileResponse(
        resolve_asset_path(asset),
        media_type=asset.content_type,
        filename=asset.filename,
        content_disposition_type="inline",
    )


def delete_asset_file(asset: AdAsset) -> None:
    delete_stored_path(asset.stored_path)


def delete_stored_path(relative_path: str) -> None:
    try:
        get_storage().delete(relative_path)
    except AppError:
        return


__all__ = [
    "ALLOWED_TYPES",
    "IMAGE_TYPES",
    "VIDEO_TYPES",
    "asset_download_response",
    "delete_asset_file",
    "delete_stored_path",
    "resolve_asset_path",
    "save_project_asset",
    "uploads_root",
]
