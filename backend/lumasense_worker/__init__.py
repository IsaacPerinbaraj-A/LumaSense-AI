"""LumaSense Worker — the analysis chain.

Carries one recording from uploaded file to stored profile in four stages:
quality control, behavioural detection, profiling, and report refresh.

This is the only process that loads the GPU stack. Everything heavy is imported
inside the function that needs it, never at module scope, so the package can be
imported — and its logic tested — on a machine with no GPU, no broker and no
database. ``tests/test_worker_laptop_safety.py`` enforces that.

The layering matters and is not accidental:

``steps/``
    What each stage actually does. Plain functions over a SQLAlchemy session.
    No Celery import anywhere beneath this package, which is what allows the
    clinical behaviour — masking, short-circuiting, evidence thresholds — to be
    tested on the development laptop where Celery is not installed.

``tasks.py``
    Thin Celery wrappers. Message handling, retries, job-row bookkeeping.

The API routes to task **names** and never imports this package, which is what
keeps torch out of the web process (build spec 1.2).
"""

from __future__ import annotations

__all__ = ["__version__"]

#: Worker version, recorded on the job rows it writes.
__version__ = "0.1.0"
