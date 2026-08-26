"""Storage on this machine's filesystem.

The provider a single-machine deployment uses. Two of these tests are about
security rather than storage: a key that escapes the media directory, and a
playback token that can be forged. Both guard video of a child, and neither
failure would be visible in normal use.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from lumasense_api.storage.local_backend import LocalStorage
from lumasense_api.storage.provider import StorageError

pytestmark = pytest.mark.laptop_safe

SECRET = "test-secret-not-a-real-one"  # noqa: S105 - a fixture, never a credential
KEY = "videos/MUL-0001/baseline/a1/abc.mp4"


@pytest.fixture
def store(tmp_path: Path) -> LocalStorage:
    """A store rooted in a temporary directory.

    Args:
        tmp_path: pytest's per-test directory.

    Returns:
        The store.
    """
    return LocalStorage(root=tmp_path, secret=SECRET)


def _put(store: LocalStorage, tmp_path: Path, key: str = KEY) -> None:
    """Place an object in the store.

    Args:
        store: the store.
        tmp_path: a directory to build the source file in.
        key: the object key.
    """
    source = tmp_path / "source.bin"
    source.write_bytes(b"recording")
    store.upload(key, source, "video/mp4")


def test_an_uploaded_object_can_be_found_and_fetched(store: LocalStorage, tmp_path: Path) -> None:
    """The round trip the worker depends on to decode a recording."""
    _put(store, tmp_path)
    assert store.exists(KEY)

    fetched = store.download(KEY, tmp_path / "out" / "copy.mp4")

    assert fetched.read_bytes() == b"recording"


def test_a_missing_object_fails_rather_than_returning_nothing(
    store: LocalStorage, tmp_path: Path
) -> None:
    """A silently empty file would be blamed on the child, not the storage."""
    with pytest.raises(StorageError):
        store.download("videos/nope.mp4", tmp_path / "copy.mp4")


def test_a_key_cannot_escape_the_media_directory(store: LocalStorage) -> None:
    """Path traversal.

    Every key is generated server-side today. That is a fact about today, not a
    security property, and this makes it irrelevant either way.
    """
    for hostile in (
        "../../etc/passwd",
        "videos/../../../secrets.env",
        "videos/../../.env",
    ):
        assert store.exists(hostile) is False
        with pytest.raises(StorageError):
            store.upload(hostile, Path(__file__), "video/mp4")


def test_a_playback_token_cannot_be_forged(store: LocalStorage, tmp_path: Path) -> None:
    """Without this, guessing a key is enough to stream a child's recording.

    Keys are predictable by design — participant code, timepoint, activity — so
    the signature is the only thing standing between a guess and the footage.
    """
    _put(store, tmp_path)
    token = store.sign(KEY)

    assert store.verify(KEY, token) is True
    assert store.verify(KEY, "0" * len(token)) is False
    # A token minted for one recording must not open another.
    assert store.verify("videos/MUL-0002/baseline/a1/xyz.mp4", token) is False


def test_a_playback_url_is_never_a_file_path(store: LocalStorage, tmp_path: Path) -> None:
    """A browser will not open `file://` from a web page, and should not.

    The point of a short-lived signed URL is that a copied link stops working;
    a filesystem path never does.
    """
    _put(store, tmp_path)

    url = store.playback_url(KEY)

    assert not url.url.startswith("file:")
    assert "token=" in url.url


def test_playback_refuses_an_object_that_is_not_there(store: LocalStorage) -> None:
    """Handing out a URL for nothing produces a 404 later, further from the cause."""
    with pytest.raises(StorageError):
        store.playback_url(KEY)


def test_deleting_really_deletes(store: LocalStorage, tmp_path: Path) -> None:
    """Retention after a consent withdrawal is a legal instruction.

    A purge that hid the file instead of removing it would let the record claim
    the footage was destroyed when it was not.
    """
    _put(store, tmp_path)

    store.delete(KEY)

    assert store.exists(KEY) is False
    assert store.path_for(KEY).exists() is False
