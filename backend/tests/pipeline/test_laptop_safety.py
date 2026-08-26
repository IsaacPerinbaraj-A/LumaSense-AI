"""The guard on build spec 1.2: no heavy library may load on the dev laptop.

The mock/real split is only real if mock mode genuinely never touches torch,
OpenCV, MediaPipe, MMDetection, Whisper or pyannote. A single module-level
``import torch`` in the real pipeline would break the promise silently - the code
would still work on the workspace PC, and would fail on an 8 GB laptop and in CI
with an unhelpful error.

These tests catch that by inspection and by import, so the promise survives future
edits rather than depending on discipline.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

PIPELINE_ROOT = Path(__file__).resolve().parents[2] / "lumasense_pipeline"
REPO_ROOT = PIPELINE_ROOT.parents[1]


def _import_roots() -> list[str]:
    """Import roots for a clean subprocess, mirroring conftest.py."""
    # One root now: every first-party package sits side by side under backend/.
    return [str(REPO_ROOT / "backend")]


#: Libraries that must never be imported at module scope anywhere in the pipeline.
HEAVY_MODULES: frozenset[str] = frozenset(
    {
        "torch",
        "torchvision",
        "cv2",
        "mediapipe",
        "mmdet",
        "mmcv",
        "whisper",
        "pyannote",
        "silero_vad",
        "sixdrepnet",
        "l2cs",
        "yolox",
        "numpy",
        "scipy",
        "pandas",
        "sklearn",
    }
)


def _module_level_imports(path: Path) -> set[str]:
    """Return the top-level package names imported at module scope in one file.

    Imports inside functions, methods and ``if TYPE_CHECKING`` blocks are ignored,
    because those are exactly the deferred imports the design relies on.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: set[str] = set()

    for node in tree.body:
        # Skip TYPE_CHECKING blocks: they never execute at runtime.
        if isinstance(node, ast.If):
            test = node.test
            is_type_checking = (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
                isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
            )
            if is_type_checking:
                continue
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module.split(".")[0])
    return found


@pytest.mark.laptop_safe
@pytest.mark.parametrize(
    "source_file",
    # vendor/ is excluded, and only from THIS check. Third-party source imports
    # torch at module scope because that is how it was written, and a network
    # definition cannot lazily import the base class it inherits from.
    #
    # The guarantee is not weakened: what matters is that importing
    # `lumasense_pipeline` stays cheap, and that is asserted directly by
    # `test_importing_the_pipeline_loads_nothing_heavy` below, in a clean
    # subprocess. The vendored module is reached only from
    # GazeEstimator.__enter__, which is real mode only, so it is never imported
    # on a laptop at all. This scan is a proxy for that guarantee; the
    # subprocess test is the guarantee.
    sorted(p for p in PIPELINE_ROOT.rglob("*.py") if "vendor" not in p.parts),
    ids=lambda path: str(path.relative_to(PIPELINE_ROOT)),
)
def test_no_heavy_import_at_module_scope(source_file: Path) -> None:
    """Every heavy dependency is imported lazily, inside the code that needs it."""
    offenders = _module_level_imports(source_file) & HEAVY_MODULES
    assert not offenders, (
        f"{source_file.relative_to(PIPELINE_ROOT)} imports {sorted(offenders)} at module scope. "
        "Move the import inside the function that needs it (build spec 1.2)."
    )


@pytest.mark.laptop_safe
def test_importing_the_pipeline_loads_nothing_heavy() -> None:
    """Importing the package and running a mock analysis pulls in no heavy library.

    Run in a subprocess so the assertion is about a clean interpreter rather than
    about whatever the test session has already imported.
    """
    roots = _import_roots()
    script = f"""
import sys
sys.path[:0] = {roots!r}

from lumasense_pipeline import AnalysisRequest, PipelineConfig, VideoRef, get_provider
from lumasense_pipeline.orchestrator import analyse
from lumasense_shared import Activity
from lumasense_shared.masking import CapabilityProfile

outcome = analyse(
    AnalysisRequest(
        video=VideoRef(
            video_id="safety-1",
            participant_code="MUL-0001",
            activity=Activity.A5,
            duration_s=150.0,
            width=1920,
            height=1080,
            fps=30.0,
            has_audio=True,
        ),
        capabilities=CapabilityProfile.permissive(),
        scenario="typical",
    ),
    get_provider(PipelineConfig()),
)
assert outcome.succeeded

heavy = sorted({sorted(HEAVY_MODULES)!r} and set({sorted(HEAVY_MODULES)!r}) & set(sys.modules))
print("HEAVY:" + ",".join(heavy))
"""
    completed = subprocess.run(  # noqa: S603 - fixed argv, our own script
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert completed.returncode == 0, completed.stderr
    line = next(
        (ln for ln in completed.stdout.splitlines() if ln.startswith("HEAVY:")),
        "HEAVY:",
    )
    loaded = [name for name in line.removeprefix("HEAVY:").split(",") if name]
    assert not loaded, (
        f"a full mock analysis loaded heavy modules: {loaded}. "
        "Mock mode must run on a CPU-only machine (build spec 1.4)."
    )


@pytest.mark.laptop_safe
def test_real_provider_is_not_imported_in_mock_mode() -> None:
    """The real provider module must not even be imported when mode is mock."""
    roots = _import_roots()
    script = f"""
import sys
sys.path[:0] = {roots!r}

from lumasense_pipeline import PipelineConfig, get_provider

get_provider(PipelineConfig())
real = [name for name in sys.modules if name.startswith("lumasense_pipeline.real")]
print("REAL:" + ",".join(sorted(real)))
"""
    completed = subprocess.run(  # noqa: S603 - fixed argv, our own script
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert completed.returncode == 0, completed.stderr
    line = next((ln for ln in completed.stdout.splitlines() if ln.startswith("REAL:")), "REAL:")
    imported = [name for name in line.removeprefix("REAL:").split(",") if name]
    assert not imported, f"mock mode imported the real pipeline: {imported}"
