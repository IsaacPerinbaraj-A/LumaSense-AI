"""The Communication Report: what it contains, and how it becomes a PDF.

``snapshot`` decides content and is pure Python over stored rows. ``render``
turns a snapshot into pages and is the only module that touches a PDF engine.
The split is what allows every clinical rule about the report to be tested on a
machine with no PDF engine installed.
"""

from __future__ import annotations

from lumasense_worker.report.render import build_html, content_digest, render_pdf
from lumasense_worker.report.snapshot import (
    STRENGTH_MIN_RATING,
    SUPPORT_MAX_RATING,
    SnapshotUnavailableError,
    build_snapshot,
)

__all__ = [
    "STRENGTH_MIN_RATING",
    "SUPPORT_MAX_RATING",
    "SnapshotUnavailableError",
    "build_html",
    "build_snapshot",
    "content_digest",
    "render_pdf",
]
