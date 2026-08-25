"""Mock object storage.

Stores nothing and serves nothing. Every path through the media API — upload,
playback, re-record, retention purge — runs against this on a laptop with no
MinIO, no bucket, and no video in existence.

URLs are deliberately obvious fakes on an unroutable host. A mock that returned
something plausible would let a broken configuration reach review looking fine.
"""

from __future__ import annotations

from lumasense_api.storage.provider import (
    PLAYBACK_URL_TTL,
    UPLOAD_URL_TTL,
    SignedUrl,
    expiry,
)

#: Resolves nowhere, on purpose. `.invalid` is reserved by RFC 2606.
MOCK_HOST = "https://mock-storage.invalid"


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

    def remember(self, key: str) -> None:
        """Mark a key as present, as a completed upload would.

        Args:
            key: the object key.
        """
        self._keys.add(key)
