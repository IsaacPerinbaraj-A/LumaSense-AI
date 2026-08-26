"""The four Celery tasks, by the names the API routes to.

Deliberately thin. Everything a task does is in :mod:`lumasense_worker.steps`;
what lives here is message handling — claiming the job row, deciding whether a
failure is worth retrying, and making sure the row says what happened even when
the task did not survive.

**The failure bookkeeping runs in its own transaction.** When a stage raises, the
transaction it was running in rolls back, and that would discard the very row
that records the failure — leaving a job stuck at ``queued`` forever with
nothing to say why. The same lesson as the failed-login audit entry in the API.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

from lumasense_api.db.models import AnalysisJob
from lumasense_shared.generated.constants import JobStage, JobStatus
from lumasense_worker.celery_app import app
from lumasense_worker.db import task_session
from lumasense_worker.settings import get_settings
from lumasense_worker.steps import (
    StepError,
    StepOutcome,
    claim_job,
    finish_job,
)
from lumasense_worker.steps import (
    refresh_report as refresh_report_step,
)
from lumasense_worker.steps import (
    run_detection as run_detection_step,
)
from lumasense_worker.steps import (
    run_profile as run_profile_step,
)
from lumasense_worker.steps import (
    run_quality_control as run_quality_control_step,
)

logger = logging.getLogger("lumasense.worker")

#: First retry delay, in seconds. Doubles each attempt up to the cap.
RETRY_BASE_S = 30

#: Longest a retry ever waits. A recording that has failed four times needs an
#: operator, not a fifth attempt an hour later.
RETRY_MAX_S = 600

Step = Callable[[Session, uuid.UUID], StepOutcome]


def backoff_for(retries: int) -> int:
    """How long to wait before the next attempt.

    Args:
        retries: how many attempts have already been made.

    Returns:
        The delay in seconds.
    """
    return int(min(RETRY_MAX_S, RETRY_BASE_S * (2**retries)))


def _record_failure(
    video_id: uuid.UUID,
    stage: JobStage,
    task_id: str | None,
    message: str,
) -> None:
    """Mark a stage's job row failed, in a transaction of its own.

    Args:
        video_id: which recording.
        stage: which stage.
        task_id: the Celery task id, when there is one.
        message: a non-clinical description of the failure.
    """
    try:
        with task_session() as session:
            job = None
            if task_id:
                job = session.scalars(
                    sa.select(AnalysisJob).where(AnalysisJob.celery_task_id == task_id).limit(1)
                ).first()
            if job is None:
                job = session.scalars(
                    sa.select(AnalysisJob)
                    .where(
                        AnalysisJob.video_id == video_id,
                        AnalysisJob.stage == stage,
                        AnalysisJob.status.in_([JobStatus.QUEUED, JobStatus.RUNNING]),
                    )
                    .order_by(AnalysisJob.queued_at)
                    .limit(1)
                ).first()
            if job is None:
                return
            job.status = JobStatus.FAILED
            job.finished_at = datetime.now(UTC)
            job.error = message
    except Exception:  # pragma: no cover - the database is already in trouble
        # Never let bookkeeping mask the original failure: the task is about to
        # re-raise it, and that is the error worth seeing.
        logger.exception("could not record the failure of stage %s", stage)


def _execute(task: Any, stage: JobStage, video_id: str, step: Step) -> dict[str, Any]:
    """Run one stage and keep its job row honest.

    Args:
        task: the bound Celery task.
        stage: which stage.
        video_id: the recording's id, as a string over the wire.
        step: the function that does the work.

    Returns:
        A JSON-serialisable summary of what the stage did.

    Raises:
        StepError: for a failure that will not be retried.
        Retry: to schedule another attempt.
    """
    identifier = uuid.UUID(video_id)
    task_id = getattr(task.request, "id", None)

    try:
        with task_session() as session:
            job = claim_job(session, video_id=identifier, stage=stage, task_id=task_id)
            outcome = step(session, identifier)
            finish_job(job, outcome)
        return {
            "stage": str(outcome.stage),
            "status": str(outcome.status),
            "detail": outcome.detail,
            **outcome.payload,
        }
    except StepError as error:
        _record_failure(identifier, stage, task_id, str(error))
        if error.retryable and task.request.retries < get_settings().max_retries:
            raise task.retry(exc=error, countdown=backoff_for(task.request.retries)) from error
        raise
    except Exception as error:
        # Unexpected. The message is deliberately generic on the row — the
        # traceback goes to the log, where a participant code in a path is not
        # sitting in a table a clinician can read.
        logger.exception("stage %s failed for a recording", stage)
        _record_failure(identifier, stage, task_id, "the stage failed unexpectedly")
        if task.request.retries < get_settings().max_retries:
            raise task.retry(exc=error, countdown=backoff_for(task.request.retries)) from error
        raise


# Celery ships no type information, so its decorator erases the signature.
@app.task(bind=True, name="lumasense_worker.tasks.run_quality_control")  # type: ignore[misc]
def run_quality_control(self: Any, video_id: str) -> dict[str, Any]:
    """Stage one: automatic video quality control.

    Args:
        self: the bound task.
        video_id: which recording.

    Returns:
        A summary of the outcome.
    """
    return _execute(self, JobStage.QC, video_id, run_quality_control_step)


# Celery ships no type information, so its decorator erases the signature.
@app.task(bind=True, name="lumasense_worker.tasks.run_detection")  # type: ignore[misc]
def run_detection(self: Any, video_id: str) -> dict[str, Any]:
    """Stage two: behavioural feature extraction.

    Args:
        self: the bound task.
        video_id: which recording.

    Returns:
        A summary of the outcome.
    """
    return _execute(self, JobStage.DETECT, video_id, run_detection_step)


# Celery ships no type information, so its decorator erases the signature.
@app.task(bind=True, name="lumasense_worker.tasks.run_profile")  # type: ignore[misc]
def run_profile(self: Any, video_id: str) -> dict[str, Any]:
    """Stage three: the six-domain profile and overall level.

    Args:
        self: the bound task.
        video_id: any recording in the session to profile.

    Returns:
        A summary of the outcome.
    """
    return _execute(self, JobStage.PROFILE, video_id, run_profile_step)


# Celery ships no type information, so its decorator erases the signature.
@app.task(bind=True, name="lumasense_worker.tasks.refresh_report")  # type: ignore[misc]
def refresh_report(self: Any, video_id: str) -> dict[str, Any]:
    """Stage four: render any report waiting on this participant.

    Args:
        self: the bound task.
        video_id: any recording belonging to the participant.

    Returns:
        A summary of the outcome.
    """
    return _execute(self, JobStage.REPORT_REFRESH, video_id, refresh_report_step)
