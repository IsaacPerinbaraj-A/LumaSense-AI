"""Mock object storage.

Stores nothing and serves nothing. Every path through the media API — upload,
playback, re-record, retention purge — runs against this on a laptop with no
MinIO, no bucket, and no video in existence.

URLs are deliberately obvious fakes on an unroutable host. A mock that returned
something plausible would let a broken configuration reach review looking fine.
"""

from __future__ import annotations

from pathlib import Path

from lumasense_api.storage.provider import (
    PLAYBACK_URL_TTL,
    UPLOAD_URL_TTL,
    SignedUrl,
    StorageError,
    expiry,
)

#: Resolves nowhere, on purpose. `.invalid` is reserved by RFC 2606.
MOCK_HOST = "https://mock-storage.invalid"

#: What a mock download writes. Not a valid MP4, and deliberately so: anything
#: that tried to decode this should fail loudly rather than treat mock mode as
#: real footage.
MOCK_OBJECT_BYTES = b"lumasense-mock-object\n"


class MockStorage:
    """In-memory storage that holds only key names."""

    def __init__(self) -> None:
        self._keys: set[str] = set()

    @property
    def mode(self) -> str:
        """Which implementation this is.

        Returns:
            Always ``mock``.
        """
        return "mock"

    def playback_url(self, key: str) -> SignedUrl:
        """Issue a fake playback URL.

        Args:
            key: the object key.

        Returns:
            A URL on an unroutable host, with a real expiry so the expiry logic
            is still exercised.
        """
        return SignedUrl(f"{MOCK_HOST}/playback/{key}", expiry(PLAYBACK_URL_TTL))

    def upload_url(self, key: str) -> SignedUrl:
        """Issue a fake upload URL and record the key.

        Args:
            key: the object key.

        Returns:
            A URL on an unroutable host.
        """
        self._keys.add(key)
        return SignedUrl(f"{MOCK_HOST}/upload/{key}", expiry(UPLOAD_URL_TTL))

    def delete(self, key: str) -> None:
        """Forget a key.

        Args:
            key: the object key.
        """
        self._keys.discard(key)

    def exists(self, key: str) -> bool:
        """Whether a key is known.

        Args:
            key: the object key.

        Returns:
            True if the key was issued an upload URL or marked present.
        """
        return key in self._keys

    def download(self, key: str, destination: Path) -> Path:
        """Write a placeholder file standing in for the object.

        The mock analysis provider never decodes what it is handed — it returns
        fixtures — so the bytes are irrelevant.

        Any key succeeds, and that is deliberate. This store is a fiction: it
        holds names, never bytes, and its set of keys is empty in every process
        that did not perform the upload itself. Refusing an unknown key would
        conflate "mock storage" with "real storage that happens to be empty",
        and would break analysis of any recording this process did not receive —
        including every seeded one.

        The question that actually matters, whether an upload ever completed, is
        answered by `video.object_key` on the database row, and the quality
        control stage checks it before reaching this method at all.

        Args:
            key: the object key.
            destination: where to write it.

        Returns:
            The path written.
        """
        self._keys.add(key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(MOCK_OBJECT_BYTES)
        return destination

    def upload(self, key: str, source: Path, content_type: str) -> None:
        """Record that a generated file was stored.

        The bytes are dropped. What the tests need to know is that the key was
        written and is now fetchable, which is what a caller goes on to assert.

        Args:
            key: the object key.
            source: the local file. Read only to fail loudly if it is missing,
                which is the bug a mock that accepted anything would hide.
            content_type: the MIME type. Unused here.

        Raises:
            StorageError: if the local file does not exist.
        """
        del content_type
        if not source.is_file():
            message = "the file to store does not exist"
            raise StorageError(message)
        self._keys.add(key)

    def remember(self, key: str) -> None:
        """Mark a key as present, as a completed upload would.

        Args:
            key: the object key.
        """
        self._keys.add(key)
