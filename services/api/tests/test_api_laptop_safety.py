"""The guard on build spec 1.2, for the API service.

The pipeline has its own version of this test for torch, OpenCV and MediaPipe.
The API's heavy dependencies are different in kind but the same in consequence:
``minio`` and ``celery`` are small libraries that expect a **server** to be
running. Importing either at module scope would mean every web process reaches
for a bucket or a broker the moment anything touched storage — working on the
workspace PC, failing on an 8 GB laptop and in CI with an unhelpful error.

These tests catch that by inspection and by import, so the promise survives
future edits rather than depending on discipline.
"""

from __future__ import annotations

import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

API_ROOT = Path(__file__).resolve().parents[1] / "lumasense_api"
REPO_ROOT = API_ROOT.parents[2]

pytestmark = pytest.mark.laptop_safe

#: Libraries that must never be imported at module scope in services/api. Each
#: one needs a running server; none may be a precondition for mock mode.
SERVER_BOUND_MODULES: frozenset[str] = frozenset(
    {
        "minio",
        "celery",
        "kombu",
        "redis",
        "firebase_admin",
        "weasyprint",
    }
)


def _api_sources() -> list[Path]:
    """Every Python file in the API package.

    Returns:
        Paths to check.
    """
    return sorted(API_ROOT.rglob("*.py"))


def _module_level_imports(path: Path) -> set[str]:
    """Top-level module names imported at module scope.

    Imports nested inside a function or method are fine — that is the whole
    point of a lazy import — so only module-scope statements are collected.

    Args:
        path: the file to inspect.

    Returns:
        The top-level module names imported at module scope.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module.split(".")[0])
    return found


@pytest.mark.parametrize("source_file", _api_sources(), ids=lambda p: p.name)
def test_no_server_bound_import_at_module_scope(source_file: Path) -> None:
    offenders = _module_level_imports(source_file) & SERVER_BOUND_MODULES
    assert not offenders, (
        f"{source_file.relative_to(API_ROOT)} imports {sorted(offenders)} at module scope. "
        "Move the import inside the function that needs it (build spec 1.2)."
    )


def test_importing_the_api_loads_no_server_client() -> None:
    # A subprocess, because this process may already have imported something.
    # The check is what a *fresh* API process loads, which is what deploys.
    watched = sorted(SERVER_BOUND_MODULES)
    script = (
        "import sys;"
        "import lumasense_api.main;"
        "import lumasense_api.storage;"
        "import lumasense_api.jobs;"
        "import lumasense_api.push;"
        f"watched = set({watched!r});"
        "loaded = sorted(m for m in sys.modules if m.split('.')[0] in watched);"
        "print(','.join(loaded))"
    )
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPO_ROOT,
        env={
            # Inherit the real environment: on Windows, a blank PATH and
            # SYSTEMROOT stop asyncio loading its event loop at all, which
            # fails the test for a reason unrelated to what it checks.
            **os.environ,
            "PYTHONPATH": (
                f"{REPO_ROOT / 'services' / 'api'}"
                f"{';' if sys.platform == 'win32' else ':'}"
                f"{REPO_ROOT / 'packages' / 'shared' / 'python'}"
            ),
            "LUMASENSE_MODE": "mock",
            "LUMASENSE_DB_SCHEMA": "",
            "LUMASENSE_DATABASE_URL": "sqlite+aiosqlite://",
        },
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "", (
        f"importing the API loaded {result.stdout.strip()}. "
        "Mock mode must need no broker and no bucket."
    )


def test_mock_mode_selects_the_mock_backends() -> None:
    from lumasense_api.jobs import get_queue
    from lumasense_api.push import get_push_sender
    from lumasense_api.storage import get_storage

    # The tests configure mock mode; a real backend here would mean an
    # unconfigured process could reach for infrastructure it was not told about.
    assert get_storage().mode == "mock"
    assert get_queue().mode == "mock"
    assert get_push_sender().mode == "mock"


def test_a_mock_playback_url_is_obviously_not_real() -> None:
    from lumasense_api.storage import get_storage

    # A mock that returned something plausible would let a broken configuration
    # reach review looking fine. `.invalid` is reserved by RFC 2606.
    url = get_storage().playback_url("videos/MUL-0001/baseline/a1/x.mp4").url
    assert ".invalid" in url
