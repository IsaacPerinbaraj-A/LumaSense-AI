"""Repository-invariant tests.

These run on the dev laptop and in CI: pure logic, no database, no GPU, no
network and no heavy imports (build spec Section 1.2).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

#: Top-level directories the repository layout mandates.
#:
#: Flattened from the original per-service tree (build spec Section 3) to two
#: obvious halves: everything Python under `backend/`, the web app under
#: `frontend/`. The spec and its generated mirrors stay in `shared/` because
#: they feed all three surfaces, and `mobile/` is parked until the web app
#: covers every role including parents.
REQUIRED_DIRECTORIES = (
    "backend",
    "backend/lumasense_api",
    "backend/lumasense_worker",
    "backend/lumasense_pipeline",
    "backend/lumasense_ml",
    "backend/lumasense_shared",
    "backend/tests",
    "frontend",
    "mobile",
    "shared/spec",
    "shared/codegen",
    "infra",
    "docs",
)

#: Files that must never be committed: real secrets, model weights, media, keys.
FORBIDDEN_TRACKED_SUFFIXES = (
    ".pt",
    ".pth",
    ".onnx",
    ".safetensors",
    ".jks",
    ".pem",
    ".mp4",
    ".mov",
    ".wav",
)


def _tracked_files() -> list[str]:
    """Return every path in the git index, POSIX-separated."""
    result = subprocess.run(  # noqa: S603 - fixed argv, no shell, no user input
        ["git", "ls-files"],  # noqa: S607 - git is resolved from PATH by design
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in result.stdout.splitlines() if line]


@pytest.mark.laptop_safe
@pytest.mark.parametrize("relative_path", REQUIRED_DIRECTORIES)
def test_required_directory_exists(relative_path: str) -> None:
    """Every directory in the mandated repository layout is present."""
    assert (REPO_ROOT / relative_path).is_dir(), f"missing required directory: {relative_path}"


@pytest.mark.laptop_safe
def test_no_secrets_or_weights_are_tracked() -> None:
    """No real .env file, model weight, key or participant media is in the index."""
    offenders: list[str] = []
    for path in _tracked_files():
        name = path.rsplit("/", maxsplit=1)[-1]
        is_real_env_file = name == ".env" or (
            name.startswith(".env.") and not name.endswith(".example")
        )
        is_forbidden_binary = path.endswith(FORBIDDEN_TRACKED_SUFFIXES) and "/fixtures/" not in path
        if is_real_env_file or is_forbidden_binary:
            offenders.append(path)
    assert not offenders, f"forbidden files are tracked by git: {offenders}"


@pytest.mark.laptop_safe
def test_mode_switch_is_documented() -> None:
    """Both mode switches, and the legacy MULCOM_MODE alias, are in the README."""
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "LUMASENSE_MODE=mock|real" in readme
    assert "MULCOM_MODE=mock|real" in readme
    assert "NEXT_PUBLIC_API_MODE=mock|real" in readme


@pytest.mark.laptop_safe
def test_verbatim_clinical_wording_is_recorded() -> None:
    """The two verbatim clinical strings are stated in the root README.

    Both are reproduced exactly wherever AI output is shown (build spec
    Sections 2.10 and 2.11); the canonical constants land in
    ``packages/shared`` in phase P1.
    """
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "Decision support \u2014 not a replacement for clinical assessment." in readme
    assert "Suggested intervention priorities for SLP review" in readme
