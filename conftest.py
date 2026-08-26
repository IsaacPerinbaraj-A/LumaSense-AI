"""Pytest bootstrap for the monorepo.

Makes the in-repo Python packages importable without an install step, so the
laptop-safe suite runs identically on the dev laptop, in CI and in a container.

Two roots are enough now that every Python package lives under ``backend/``:
the repository root, for ``shared.codegen``, and ``backend`` itself, which
holds ``lumasense_api``, ``lumasense_worker``, ``lumasense_pipeline``,
``lumasense_ml`` and ``lumasense_shared`` side by side.

Nothing in this file imports a heavy library, so collection stays fast and
GPU-free (build spec Section 1.2).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent

#: Directories prepended to ``sys.path`` before collection, in priority order.
IMPORT_ROOTS = (
    REPO_ROOT,
    REPO_ROOT / "backend",
)

for _root in IMPORT_ROOTS:
    _path = str(_root)
    if _root.is_dir() and _path not in sys.path:
        sys.path.insert(0, _path)
