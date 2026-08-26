"""Object storage on this machine's filesystem.

The third implementation of :class:`~lumasense_api.storage.provider.StorageProvider`,
and the one a single-machine deployment wants. Mock storage keeps nothing, MinIO
needs a server; this keeps the bytes in a directory.

For a study of this size that is not a compromise. A few thousand recordings
over eighteen months does not need an object store — it needs a disk, a backup
policy, and somewhere the ethics committee has agreed the footage may sit.

**Two things here are load-bearing.**

A key is a *relative* path chosen by this application, and it is joined to the
root and then checked. A key carrying ``..`` would otherwise write outside the
media directory — the classic path traversal — and while every key today is
generated server-side, "today" is not a security property.

Playback returns a URL the API itself serves, not a ``file://`` path. A browser
will not open ``file://`` from a web page, and it should not: the point of a
short-lived signed URL is that a copied link stops working.
"""

from __future__ import annotations

import hmac
import shutil
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote

from lumasense_api.storage.provider import (
    PLAYBACK_URL_TTL,
    UPLOAD_URL_TTL,
    SignedUrl,
    StorageError,
    expiry,
)


class LocalStorage:
    """Storage backed by a directory on this machine."""

    def __init__(self, root: Path, secret: str, base_url: str = "") -> None:
        """Configure the store.

        Args:
            root: the directory holding participant media.
            secret: signs playback tokens. The JWT secret is reused: both are
                process secrets of the same sensitivity, and a second one to
                lose helps nobody.
            base_url: how a browser reaches this API. Empty yields a relative
                URL, which is correct when the app and API share an origin.
        """
        self._root = root
        self._secret = secret.encode("utf-8")
        self._base_url = base_url.rstrip("/")

    @property
    def mode(self) -> str:
        """Which implementation this is.

        Returns:
            Always ``local``.
        """
        return "local"

    def _resolve(self, key: str) -> Path:
        """Turn an object key into a path inside the media root.

        Args:
            key: the object key.

        Returns:
            The absolute path.

        Raises:
            StorageError: if the key escapes the root. Every key is generated
                server-side today; this makes that irrelevant rather than
                relying on it.
        """
        candidate = (self._root / key).resolve()
        root = self._root.resolve()
        if not candidate.is_relative_to(root):
            message = "the requested object key is not valid"
            raise StorageError(message)
        return candidate

    def sign(self, key: str) -> str:
        """Mint a playback token for one object.

        Args:
            key: the object key.

        Returns:
            A hex signature.
        """
        return hmac.new(self._secret, key.encode("utf-8"), sha256).hexdigest()

    def verify(self, key: str, token: str) -> bool:
        """Check a playback token.

        Args:
            key: the object key.
            token: the signature presented.

        Returns:
            True if it matches.
        """
        # Constant-time: a signature compared with == leaks its prefix through
        # timing, and this one guards video of a child.
        return hmac.compare_digest(self.sign(key), token)

    def playback_url(self, key: str) -> SignedUrl:
        """Issue a URL the API will serve this object from.

        Args:
            key: the object key.

        Returns:
            The URL and its expiry.

        Raises:
            StorageError: if the object is not present.
        """
        if not self.exists(key):
            message = "the requested object is not present"
            raise StorageError(message)
        url = f"{self._base_url}/api/v1/media/{quote(key)}?token={self.sign(key)}"
        return SignedUrl(url, expiry(PLAYBACK_URL_TTL))

    def upload_url(self, key: str) -> SignedUrl:
        """Issue the endpoint a client should PUT this object to.

        Args:
            key: the object key.

        Returns:
            The URL and its expiry.
        """
        url = f"{self._base_url}/api/v1/media/{quote(key)}?token={self.sign(key)}"
        return SignedUrl(url, expiry(UPLOAD_URL_TTL))

    def delete(self, key: str) -> None:
        """Remove an object permanently.

        Args:
            key: the object key.

        Raises:
            StorageError: if the removal fails. A retention purge that silently
                did nothing is worse than one that failed loudly, because the
                record would claim the data was destroyed.
        """
        path = self._resolve(key)
        try:
            path.unlink(missing_ok=True)
        except OSError as error:
            message = "could not delete the requested object"
            raise StorageError(message) from error

    def exists(self, key: str) -> bool:
        """Whether an object is present.

        Args:
            key: the object key.

        Returns:
            True if the file exists.
        """
        try:
            return self._resolve(key).is_file()
        except StorageError:
            return False

    def download(self, key: str, destination: Path) -> Path:
        """Copy an object out of the store.

        Args:
            key: the object key.
            destination: where to write it.

        Returns:
            The path written.

        Raises:
            StorageError: if the object is missing.
        """
        source = self._resolve(key)
        if not source.is_file():
            message = "could not fetch the requested object"
            raise StorageError(message)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        return destination

    def upload(self, key: str, source: Path, content_type: str) -> None:
        """Put a locally-produced file into the store.

        Args:
            key: the object key.
            source: the local file.
            content_type: the MIME type. Not stored — the filesystem has no
                place to keep it, and every consumer already knows what it
                asked for.

        Raises:
            StorageError: if the file cannot be written.
        """
        del content_type
        if not source.is_file():
            message = "the file to store does not exist"
            raise StorageError(message)
        destination = self._resolve(key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copyfile(source, destination)
        except OSError as error:
            message = "could not store the generated object"
            raise StorageError(message) from error

    def path_for(self, key: str) -> Path:
        """Where an object lives on disk.

        Used by the media route that streams a file back, which needs the path
        rather than a copy.

        Args:
            key: the object key.

        Returns:
            The absolute path, which may not exist yet.
        """
        return self._resolve(key)
