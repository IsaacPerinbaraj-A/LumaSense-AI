"""Object storage: the provider seam and its implementations."""

from functools import lru_cache

from lumasense_api.settings import get_settings
from lumasense_api.storage.mock import MockStorage
from lumasense_api.storage.provider import (
    PLAYBACK_URL_TTL,
    UPLOAD_URL_TTL,
    SignedUrl,
    StorageError,
    StorageProvider,
    expiry,
    object_key,
)


@lru_cache(maxsize=1)
def get_storage() -> StorageProvider:
    """Return the configured storage provider.

    The one place that decides which backend is in use. ``mock`` is the default,
    so an unconfigured process can never reach for a bucket it was not told
    about.

    Returns:
        The provider.
    """
    settings = get_settings()
    if settings.mode != "real":
        return MockStorage()

    # Imported here rather than at module scope: importing it eagerly would load
    # the MinIO client into every process, including those that never touch it.
    from lumasense_api.storage.minio_backend import MinioStorage

    return MinioStorage(
        endpoint=settings.minio_endpoint,
        access_key=(
            settings.minio_access_key.get_secret_value() if settings.minio_access_key else ""
        ),
        secret_key=(
            settings.minio_secret_key.get_secret_value() if settings.minio_secret_key else ""
        ),
        bucket=settings.minio_bucket,
        secure=settings.minio_secure,
    )


__all__ = [
    "PLAYBACK_URL_TTL",
    "UPLOAD_URL_TTL",
    "MockStorage",
    "SignedUrl",
    "StorageError",
    "StorageProvider",
    "expiry",
    "get_storage",
    "object_key",
]
