"""The guard on "the worker's logic runs anywhere".

The worker is the one process that loads the GPU stack, which makes it the one
place where an eager import quietly ends the promise that this system develops on
an 8 GB laptop (build spec 1.2, 1.4). Discipline is not enough for a rule that
only breaks on someone else's machine, so this test reads what got imported.

``lumasense_worker.steps`` is the boundary that matters: it holds every clinical
decision the worker makes, and it must be importable and testable with no GPU, no
broker, no bucket and no Celery.
"""

from __future__ import annotations

import sys

import pytest

#: Libraries that must not be pulled in by importing the stage logic. Named
#: individually rather than matched by keyword: a list is reviewable, and
#: someone who needs to remove a line has to explain why.
FORBIDDEN_MODULES = (
    "torch",
    "torchvision",
    "cv2",
    "mediapipe",
    "whisper",
    "mmdet",
    "mmcv",
    "pyannote",
    "yolox",
    "l2cs",
    "sixdrepnet",
    "silero_vad",
    "sklearn",
    "xgboost",
    "lightgbm",
    "mlflow",
)

#: Deployment-only libraries. Absent from the laptop entirely, so importing the
#: stage logic must not require them either.
DEPLOYMENT_MODULES = ("celery", "redis", "minio", "weasyprint", "firebase_admin")


@pytest.mark.laptop_safe
def test_importing_the_stage_logic_loads_no_heavy_library() -> None:
    """The four stages import without the GPU stack."""
    import lumasense_worker.steps  # noqa: F401

    loaded = [name for name in FORBIDDEN_MODULES if name in sys.modules]
    assert not loaded, f"importing lumasense_worker.steps loaded {loaded}"


@pytest.mark.laptop_safe
def test_importing_the_stage_logic_does_not_need_celery() -> None:
    """The stage logic is separable from the task wrappers.

    This is what makes the clinical behaviour testable here. If Celery ever
    became a hard requirement of importing a step, every test below would have
    to move to the workspace PC.
    """
    import lumasense_worker.steps  # noqa: F401

    loaded = [name for name in DEPLOYMENT_MODULES if name in sys.modules]
    assert not loaded, f"importing lumasense_worker.steps loaded {loaded}"


@pytest.mark.laptop_safe
def test_report_rendering_rules_are_importable_without_a_pdf_engine() -> None:
    """The report's content rules do not depend on WeasyPrint."""
    from lumasense_worker.report.render import build_html

    assert callable(build_html)
    assert "weasyprint" not in sys.modules


@pytest.mark.laptop_safe
def test_no_step_module_imports_a_heavy_library_at_module_scope() -> None:
    """Every heavy import sits inside the function that needs it."""
    from pathlib import Path

    package = Path(__file__).resolve().parents[1] / "lumasense_worker"
    offenders: list[str] = []
    for source in sorted(package.rglob("*.py")):
        if source.name in {"celery_app.py", "tasks.py"}:
            # The two entry points a running worker loads, and the only place
            # Celery may be imported at module scope.
            continue
        for number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.strip()
            if not stripped.startswith(("import ", "from ")):
                continue
            if line.startswith((" ", "\t")):
                # Indented: inside a function, which is the pattern being asked for.
                continue
            for module in (*FORBIDDEN_MODULES, *DEPLOYMENT_MODULES):
                if stripped.startswith((f"import {module}", f"from {module}")):
                    offenders.append(f"{source.name}:{number} {stripped}")
    assert not offenders, "heavy imports at module scope: " + "; ".join(offenders)
