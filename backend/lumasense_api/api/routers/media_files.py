"""Serving stored files back, for the single-machine deployment.

MinIO issues its own presigned URLs and serves the bytes itself. Local storage
has no server, so this route is the server: it verifies the signature the
storage provider minted and streams the file.

**Two things keep this from being a hole in the system.**

The token is checked before the path is resolved, and the same 404 is returned
whether the token is wrong or the file is absent. Object keys are predictable by
design — participant code, timepoint, activity — so a route that answered
differently for "exists but unauthorised" would let anyone enumerate which
children have recordings.

It is deliberately unauthenticated. The signature *is* the credential, which is
what allows a ``<video>`` tag to play it: a browser will not attach an
Authorization header to a media element's request. That is the same bargain
MinIO's presigned URLs make, and the reason the signed URL is short-lived, never
stored on a row, and re-issued per view.
"""

from __future__ import annotations

from fastapi import APIRouter, Response
from fastapi.responses import FileResponse

from lumasense_api.api.errors import ApiError
from lumasense_api.storage import get_storage
from lumasense_api.storage.local_backend import LocalStorage

router = APIRouter(tags=["media"])

#: What each stored extension is served as. Anything unlisted is sent as a
#: download rather than rendered, so an unexpected file type cannot be
#: interpreted as markup by a browser.
_CONTENT_TYPES = {
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".pdf": "application/pdf",
    ".html": "text/html; charset=utf-8",
}


@router.get("/media/{key:path}")
async def serve_media(key: str, token: str = "") -> Response:
    """Stream a stored object to a caller holding a valid signature.

    Args:
        key: the object key, as issued in the signed URL.
        token: the signature minted with it.

    Returns:
        The file.

    Raises:
        ApiError: 404 if the signature is wrong, the file is missing, or this
            deployment does not use local storage. One response for all three:
            distinguishing them would confirm which recordings exist.
    """
    storage = get_storage()
    if not isinstance(storage, LocalStorage):
        raise ApiError(status_code=404, detail="not_found")

    if not token or not storage.verify(key, token):
        raise ApiError(status_code=404, detail="not_found")

    path = storage.path_for(key)
    if not path.is_file():
        raise ApiError(status_code=404, detail="not_found")

    suffix = path.suffix.lower()
    return FileResponse(
        path,
        media_type=_CONTENT_TYPES.get(suffix, "application/octet-stream"),
        headers={
            # A recording of a child must not be cached by an intermediary, and
            # must not sit in a shared browser cache after the URL expires.
            "Cache-Control": "no-store, private",
            "X-Content-Type-Options": "nosniff",
        },
    )
