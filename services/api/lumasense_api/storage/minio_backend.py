"""MinIO object storage. Workspace PC and deployment only.

The ``minio`` client is imported **inside** each method rather than at module
scope. Importing it eagerly would load it into every web process the moment
anything touched storage, breaking the promise that mock mode needs nothing
installed (build spec 1.2).

This module is never exercised on the development laptop. It is written, pinned
and reviewed here; it runs where the bucket is.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any

from lumasense_api.storage.provider import (
    PLAYBACK_URL_TTL,
    UPLOAD_URL_TTL,
    SignedUrl,
    StorageError,
    expiry,
)


class MinioStorage:
    """Object storage backed by MinIO."""

    def __init__(
        self,
        endpoint: str,
        access_key: str,
        secret_key: str,
        bucket: str,
        *,
        secure: bool = True,
    ) -> None:
        self._endpoint = endpoint
        self._access_key = access_key
        self._secret_key = secret_key
        self._bucket = bucket
        self._secure = secure
        self._client: Any | None = None

    @property
    def mode(self) -> str:
        """Which implementation this is.

        Returns:
            Always ``real``.
        """
        return "real"

    def _get_client(self) -> Any:
        """Build the MinIO client on first use.

        Returns:
            The client.

        Raises:
            StorageError: if the client library is absent, which means this
                process was started in real mode without the deployment
                requirements installed.
        """
        if self._client is None:
            try:
                from minio import Minio
            except ImportError as error:  # pragma: no cover - deployment only
                message = (
                    "LUMASENSE_MODE=real needs the minio client; "
                    "install services/api/requirements-real.txt"
                )
                raise StorageError(message) from error
            self._client = Minio(
                self._endpoint,
                access_key=self._access_key,
                secret_key=self._secret_key,
                secure=self._secure,
            )
        return self._client

    def playback_url(self, key: str) -> SignedUrl:
        """Issue a short-lived presigned GET.

        Args:
            key: the object key.

        Returns:
            The signed URL and its expiry.

        Raises:
            StorageError: if MinIO refuses.
        """
        return self._presign("GET", key, PLAYBACK_URL_TTL)

    def upload_url(self, key: str) -> SignedUrl:
        """Issue a presigned PUT.

        Args:
            key: the object key.

        Returns:
            The signed URL and its expiry.

        Raises:
            StorageError: if MinIO refuses.
        """
        return self._presign("PUT", key, UPLOAD_URL_TTL)

    def _presign(self, method: str, key: str, ttl: timedelta) -> SignedUrl:
        """Presign one request.

        Args:
            method: GET or PUT.
            key: the object key.
            ttl: how long the URL lives.

        Returns:
            The signed URL and its expiry.

        Raises:
            StorageError: if MinIO refuses. The message never includes the key,
                which names a participant and a timepoint.
        """
        client = self._get_client()
        try:
            url = (
                client.presigned_get_object(self._bucket, key, expires=ttl)
                if method == "GET"
                else client.presigned_put_object(self._bucket, key, expires=ttl)
            )
        except Exception as error:  # pragma: no cover - deployment only
            message = f"could not presign a {method} for the requested object"
            raise StorageError(message) from error
        return SignedUrl(str(url), expiry(ttl))

    def delete(self, key: str) -> None:
        """Remove an object permanently.

        Args:
            key: the object key.

        Raises:
            StorageError: if the removal fails. A retention purge that silently
                did nothing is worse than one that failed loudly, because the
                record would claim the data was destroyed.
        """
        try:
            self._get_client().remove_object(self._bucket, key)
        except Exception as error:  # pragma: no cover - deployment only
            message = "could not delete the requested object"
            raise StorageError(message) from error

    def exists(self, key: str) -> bool:
        """Whether an object is present.

        Args:
            key: the object key.

        Returns:
            True if MinIO can stat it.
        """
        try:
            self._get_client().stat_object(self._bucket, key)
        except Exception:  # pragma: no cover - deployment only
            return False
        return True

    def download(self, key: str, destination: Path) -> Path:
        """Fetch an object from MinIO onto local disk.

        Args:
            key: the object key.
            destination: where to write it.

        Returns:
            The path written.

        Raises:
            StorageError: if the object cannot be fetched.
        """
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._get_client().fget_object(self._bucket, key, str(destination))
        except Exception as error:  # pragma: no cover - deployment only
            # The key is deliberately absent from the message. It contains the
            # participant code, and this string reaches logs.
            message = "could not fetch the requested object"
            raise StorageError(message) from error
        return destination

    def upload(self, key: str, source: Path, content_type: str) -> None:
        """Write a local file into MinIO.

        Args:
            key: the object key.
            source: the local file.
            content_type: the MIME type to store against the object.

        Raises:
            StorageError: if the object cannot be written.
        """
        try:
            self._get_client().fput_object(
                self._bucket,
                key,
                str(source),
                content_type=content_type,
            )
        except Exception as error:  # pragma: no cover - deployment only
            message = "could not store the generated object"
            raise StorageError(message) from error
