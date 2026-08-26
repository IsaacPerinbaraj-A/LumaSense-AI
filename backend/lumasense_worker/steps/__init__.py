"""What each analysis stage does, as plain functions over a database session.

Nothing under this package imports Celery. That is the point: the clinical
behaviour — masking, short-circuiting a chain, refusing to profile thin evidence
— is testable on the development laptop, where Celery, Redis and the GPU stack
are all absent.
"""

from __future__ import annotations

from lumasense_worker.steps.base import (
    STAGE_ORDER,
    StepError,
    StepOutcome,
    blocking_reason,
    claim_job,
    fail_job,
    finish_job,
    load_video,
)
from lumasense_worker.steps.detect import run_detection
from lumasense_worker.steps.profiling import run_profile
from lumasense_worker.steps.qc import run_quality_control
from lumasense_worker.steps.report import refresh_report

__all__ = [
    "STAGE_ORDER",
    "StepError",
    "StepOutcome",
    "blocking_reason",
    "claim_job",
    "fail_job",
    "finish_job",
    "load_video",
    "refresh_report",
    "run_detection",
    "run_profile",
    "run_quality_control",
]
