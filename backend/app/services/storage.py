"""File storage backends for uploaded media.

"local" keeps files on disk (development default). "s3" stores assets in any
S3-compatible bucket (AWS S3, Cloudflare R2, Backblaze B2, MinIO) so uploads
survive redeploys on stateless hosts. Files are always served through the API
so organization-level access control stays enforced.
"""

from __future__ import annotations

import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import BinaryIO

from app.core.config import Settings, get_settings
from app.core.errors import AppError

CHUNK_SIZE = 1024 * 1024


def _too_large(max_bytes: int) -> AppError:
    return AppError(
        413,
        "file_too_large",
        f"Files must be {max_bytes // (1024 * 1024)} MB or smaller.",
    )


def _empty() -> AppError:
    return AppError(422, "empty_file", "The uploaded file is empty.")


def _not_found() -> AppError:
    return AppError(404, "asset_not_found", "Asset file not found.")


def _normalize_key(relative_path: str) -> str:
    key = relative_path.replace("\\", "/").lstrip("/")
    parts = [part for part in key.split("/") if part not in ("", ".")]
    if not parts or ".." in parts:
        raise _not_found()
    return "/".join(parts)


class LocalStorage:
    is_remote = False

    def __init__(self, root: Path) -> None:
        self.root = root

    def save(
        self,
        relative_path: str,
        fileobj: BinaryIO,
        max_bytes: int,
        content_type: str | None = None,
    ) -> int:
        absolute_path = self.root / relative_path
        absolute_path.parent.mkdir(parents=True, exist_ok=True)
        size = 0
        try:
            with absolute_path.open("wb") as handle:
                while True:
                    chunk = fileobj.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > max_bytes:
                        raise _too_large(max_bytes)
                    handle.write(chunk)
        except Exception:
            absolute_path.unlink(missing_ok=True)
            raise
        if size == 0:
            absolute_path.unlink(missing_ok=True)
            raise _empty()
        return size

    def path(self, relative_path: str) -> Path:
        candidate = (self.root / relative_path).resolve()
        try:
            candidate.relative_to(self.root)
        except ValueError as exc:
            raise _not_found() from exc
        if not candidate.is_file():
            raise _not_found()
        return candidate

    def delete(self, relative_path: str) -> None:
        candidate = (self.root / relative_path).resolve()
        try:
            candidate.relative_to(self.root)
        except ValueError:
            return
        candidate.unlink(missing_ok=True)


class S3Storage:
    is_remote = True

    def __init__(self, settings: Settings) -> None:
        missing = [
            name
            for name, value in (
                ("S3_BUCKET", settings.s3_bucket),
                ("S3_ACCESS_KEY_ID", settings.s3_access_key_id),
                ("S3_SECRET_ACCESS_KEY", settings.s3_secret_access_key),
            )
            if not value
        ]
        if missing:
            raise RuntimeError(
                "STORAGE_BACKEND=s3 requires: "
                + ", ".join(missing)
                + ". See backend/.env.example for the R2/S3 settings."
            )
        self.settings = settings
        self._client = None

    def _s3(self):
        if self._client is None:
            try:
                import boto3
                from botocore.config import Config
            except ImportError as exc:
                raise RuntimeError(
                    "boto3 is required for STORAGE_BACKEND=s3 "
                    "(pip install -r requirements.txt)"
                ) from exc
            self._client = boto3.client(
                "s3",
                endpoint_url=self.settings.s3_endpoint_url or None,
                region_name=self.settings.s3_region or None,
                aws_access_key_id=self.settings.s3_access_key_id,
                aws_secret_access_key=self.settings.s3_secret_access_key,
                config=Config(
                    signature_version="s3v4",
                    retries={"max_attempts": 3, "mode": "standard"},
                ),
            )
        return self._client

    def _upload_error(self, exc: Exception) -> AppError:
        return AppError(
            503,
            "storage_unavailable",
            "Media storage is temporarily unavailable. Try again shortly.",
        )

    def save(
        self,
        relative_path: str,
        fileobj: BinaryIO,
        max_bytes: int,
        content_type: str | None = None,
    ) -> int:
        key = _normalize_key(relative_path)
        size = 0
        spool = tempfile.SpooledTemporaryFile(max_size=8 * CHUNK_SIZE)
        try:
            while True:
                chunk = fileobj.read(CHUNK_SIZE)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    raise _too_large(max_bytes)
                spool.write(chunk)
            if size == 0:
                raise _empty()
            spool.seek(0)
            extra = {"ContentType": content_type} if content_type else None
            try:
                self._s3().upload_fileobj(
                    spool,
                    self.settings.s3_bucket,
                    key,
                    ExtraArgs=extra,
                )
            except Exception as exc:
                raise self._upload_error(exc) from exc
        finally:
            spool.close()
        return size

    def open_stream(self, relative_path: str) -> Iterator[bytes]:
        from botocore.exceptions import ClientError

        key = _normalize_key(relative_path)
        try:
            response = self._s3().get_object(
                Bucket=self.settings.s3_bucket, Key=key
            )
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code in {"NoSuchKey", "404", "NotFound"}:
                raise _not_found() from exc
            raise self._upload_error(exc) from exc
        body = response["Body"]

        def _chunks() -> Iterator[bytes]:
            try:
                yield from body.iter_chunks(CHUNK_SIZE)
            finally:
                body.close()

        return _chunks()

    def delete(self, relative_path: str) -> None:
        try:
            key = _normalize_key(relative_path)
        except AppError:
            return
        try:
            self._s3().delete_object(
                Bucket=self.settings.s3_bucket, Key=key
            )
        except Exception:
            return


def get_storage(settings: Settings | None = None) -> LocalStorage | S3Storage:
    settings = settings or get_settings()
    if settings.storage_backend == "s3":
        return S3Storage(settings)
    return LocalStorage(Path(settings.upload_dir).resolve())


__all__ = ["CHUNK_SIZE", "LocalStorage", "S3Storage", "get_storage"]
