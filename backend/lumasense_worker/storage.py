"""Getting a recording onto local disk, and getting rid of it afterwards.

A decoder needs a file. So for the length of one analysis — and no longer — a
child's recording exists unencrypted on the worker's filesystem. That is
unavoidable and it is the most exposed the footage ever gets, so the window is
made as narrow as the work allows: the file is deleted in a ``finally`` block,
whether the analysis succeeded, failed, or the task was killed part-way.

The provider seam is the API's. There is exactly one definition of how an object
is fetched, and swapping MinIO for whatever NIEPMD's ethics committee ends up
approving (``docs/SECURITY_NOTES.md``) changes one module, not two services.
"""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID

from lumasense_api.storage import StorageError, get_storage
from lumasense_worker.settings import get_settings


@contextmanager
def fetched_video(video_id: UUID, object_key: str) -> Iterator[Path]:
    """Pull a recording into scratch space for the duration of one analysis.

    Args:
        video_id: the recording's id, used to name the scratch directory so two
            concurrent tasks cannot collide.
        object_key: where the object lives in the store.

    Yields:
        The local path to the recording.

    Raises:
        StorageError: if the object cannot be fetched. The caller treats this as
            an infrastructure failure and retries — unlike a quality failure,
            which is a clinical result and is not retried.
    """
    scratch = get_settings().work_path / str(video_id)
    # The suffix is kept: some decoders sniff the container from the extension
    # before falling back to probing the bytes.
    destination = scratch / f"recording{Path(object_key).suffix or '.mp4'}"
    try:
        yield get_storage().download(object_key, destination)
    finally:
        # Not best-effort by choice — a scratch directory that survives leaves
        # a child's recording on disk with nothing scheduled to remove it.
        shutil.rmtree(scratch, ignore_errors=True)


def probe_object(object_key: str) -> bool:
    """Whether the store still holds an object.

    Used before a retry: re-running an analysis whose source was purged by the
    retention job should stop, not retry until it exhausts its attempts.

    Args:
        object_key: the object key.

    Returns:
        True if the object is present.
    """
    try:
        return get_storage().exists(object_key)
    except StorageError:
        return False
