"""Object storage, behind a provider seam.

Participant video is the most sensitive thing this system holds, and where it
may be stored is still an open question for NIEPMD's ethics committee
(``docs/SECURITY_NOTES.md``). So nothing above this module names MinIO, S3, or a
filesystem: they ask a :class:`StorageProvider` for a key and a short-lived URL.

Two implementations, chosen by ``LUMASENSE_MODE``:

``mock``
    Keeps nothing. Returns deterministic keys and clearly-fake URLs, so the web
    app and the tests exercise every path without a server, a bucket, or a byte
    of video existing anywhere. This is what runs on the development laptop.

``real``
    MinIO, on NIEPMD hardware. Imported lazily — a module-level import would
    pull a client library into every web process and break the promise that mock
    mode needs nothing.

**A playback URL is always short-lived and always re-issued.** It is never
stored on a row: a URL outlives its signature, gets copied into logs, exports
and browser history, and turns a database record into a link to a child's face.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol

#: How long a playback URL stays valid. Long enough to start a video, short
#: enough that a copied link is useless by the time it reaches anywhere else.
PLAYBACK_URL_TTL = timedelta(minutes=15)

#: How long an upload URL stays valid. Longer, because a parent on a slow mobile
#: connection may take a while to finish a five-activity session.
UPLOAD_URL_TTL = timedelta(hours=6)


class StorageError(RuntimeError):
    """The storage backend could not satisfy the request."""


@dataclass(frozen=True, slots=True)
class SignedUrl:
    """A time-limited URL and the moment it stops working."""

    url: str
    expires_at: datetime


def object_key(
    participant_code: str,
    timepoint: str,
    activity: str,
    video_id: str,
    extension: str = ".mp4",
) -> str:
    """Build the storage key for one recording.

    Keyed by participant **code**, never by name: an object key ends up in
    bucket listings, access logs and backup manifests, none of which have the
    identity vault's protections.

    Args:
        participant_code: the participant code.
        timepoint: baseline, m6 or m12.
        activity: the activity tag, a1-a5.
        video_id: the video's id, so re-records do not overwrite each other.
        extension: the container the bytes are in, leading dot included. The
            suffix is what decides the Content-Type a stored recording is
            served under, so a WebM filed as ``.mp4`` reaches a clinician as an
            unplayable ``video/mp4``. Defaults to the mobile app's MP4, which
            is what a slot reserved before the bytes exist has to assume.

    Returns:
        The object key.
    """
    return f"videos/{participant_code}/{timepoint}/{activity}/{video_id}{extension}"


class StorageProvider(Protocol):
    """What the API needs from an object store."""

    @property
    def mode(self) -> str:
        """Which implementation this is.

        Returns:
            ``mock`` or ``real``.
        """
        ...

    def playback_url(self, key: str) -> SignedUrl:
        """Issue a short-lived URL for viewing an object.

        Args:
            key: the object key.

        Returns:
            The signed URL and its expiry.

        Raises:
            StorageError: if the object cannot be served.
        """
        ...

    def upload_url(self, key: str) -> SignedUrl:
        """Issue a URL for uploading an object.

        Args:
            key: the object key.

        Returns:
            The signed URL and its expiry.
        """
        ...

    def delete(self, key: str) -> None:
        """Remove an object permanently.

        Used by the retention purge after consent withdrawal, where "removed"
        has to mean removed rather than hidden.

        Args:
            key: the object key.
        """
        ...

    def exists(self, key: str) -> bool:
        """Whether an object is present.

        Args:
            key: the object key.

        Returns:
            True if the object exists.
        """
        ...

    def download(self, key: str, destination: Path) -> Path:
        """Copy an object out of the store onto local disk.

        The analysis worker needs the actual bytes: a decoder reads a file, not
        a URL. Fetching through a signed URL would work but would send a
        child's recording out to the public endpoint and back for no reason,
        so the worker pulls it directly instead.

        Args:
            key: the object key.
            destination: where to write it. Parent directories are created.

        Returns:
            The path written, which is ``destination``.

        Raises:
            StorageError: if the object is missing or cannot be read.
        """
        ...

    def upload(self, key: str, source: Path, content_type: str) -> None:
        """Put a locally-produced file into the store.

        Video arrives from a family's phone through tus and never passes through
        this call. What does is what the system generates: the report PDF. It is
        written server-side, so there is no browser to hand a signed URL to.

        Args:
            key: the object key to write.
            source: the local file.
            content_type: the MIME type to store against the object.

        Raises:
            StorageError: if the object cannot be written.
        """
        ...


def expiry(ttl: timedelta) -> datetime:
    """Return the moment a URL issued now would expire.

    Args:
        ttl: how long it lives.

    Returns:
        The expiry timestamp.
    """
    return datetime.now(UTC) + ttl
