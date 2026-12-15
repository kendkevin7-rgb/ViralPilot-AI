import io
import math

import pytest

from app.core.config import Settings
from app.core.errors import AppError
from app.services.storage import LocalStorage, S3Storage, get_storage


def _upload(data: bytes) -> io.BytesIO:
    handle = io.BytesIO(data)
    handle.name = "asset.bin"
    return handle


def test_local_storage_save_read_delete(tmp_path):
    storage = LocalStorage(tmp_path)
    relative_path = "org/project/asset.bin"
    size = storage.save(relative_path, _upload(b"hello media"), 1024)
    assert size == 11

    saved = storage.path(relative_path)
    assert saved.is_file()
    assert saved.read_bytes() == b"hello media"

    storage.delete(relative_path)
    assert not saved.exists()


def test_local_storage_rejects_oversized_and_empty_files(tmp_path):
    storage = LocalStorage(tmp_path)
    with pytest.raises(AppError) as too_large:
        storage.save("a/asset.bin", _upload(b"x" * 32), max_bytes=16)
    assert too_large.value.status_code == 413

    with pytest.raises(AppError) as empty:
        storage.save("a/empty.bin", _upload(b""), max_bytes=16)
    assert empty.value.status_code == 422


def test_local_storage_blocks_traversal(tmp_path):
    storage = LocalStorage(tmp_path)
    with pytest.raises(AppError) as missing:
        storage.path("../../etc/passwd")
    assert missing.value.status_code == 404


def test_s3_storage_requires_credentials():
    with pytest.raises(RuntimeError) as excinfo:
        S3Storage(
            Settings(
                storage_backend="s3",
                s3_bucket="",
                s3_access_key_id="",
                s3_secret_access_key="",
            )
        )
    message = str(excinfo.value)
    assert "S3_BUCKET" in message
    assert "S3_ACCESS_KEY_ID" in message
    assert "S3_SECRET_ACCESS_KEY" in message


def test_s3_storage_accepts_full_configuration():
    settings = Settings(
        storage_backend="s3",
        s3_bucket="media-bucket",
        s3_endpoint_url="https://account.r2.cloudflarestorage.com",
        s3_access_key_id="key-id",
        s3_secret_access_key="secret",
    )
    storage = S3Storage(settings)
    assert storage.is_remote is True


def test_get_storage_defaults_to_local():
    storage = get_storage()
    assert isinstance(storage, LocalStorage)
    assert storage.is_remote is False


def test_local_storage_chunk_writes_match_size(tmp_path):
    storage = LocalStorage(tmp_path)
    payload = b"x" * (math.ceil(2.5 * 1024 * 1024))
    size = storage.save("big/asset.bin", _upload(payload), len(payload))
    assert size == len(payload)
    assert storage.path("big/asset.bin").stat().st_size == len(payload)
