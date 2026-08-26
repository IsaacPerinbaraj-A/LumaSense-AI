"""Shared plumbing for the four stages.

Two things live here that every stage needs and that are easy to get subtly
wrong: the job row's lifecycle, and the decision to stop.

**Stopping matters.** The API enqueues the stages as a Celery chain of immutable
signatures, which means a chain does not halt when a stage decides the work
should not continue — every later task still receives its ``video_id`` and runs.
That is the right shape for the failure case (each stage records its own
outcome) but it means each stage has to ask, first, whether it should be doing
anything at all. A recording that failed quality control must not be profiled:
the whole point of asking a family to record again is that what they sent cannot
support a rating.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Session

from lumasense_api.db.models import AnalysisJob, Video
from lumasense_shared.generated.constants import JobStage, JobStatus, VideoStatus

#: The stages in the order the API chains them. A stage is blocked by the
#: failure of anything earlier in this tuple, and by nothing after it.
STAGE_ORDER: tuple[JobStage, ...] = (
    JobStage.QC,
    JobStage.DETECT,
    JobStage.PROFILE,
    JobStage.REPORT_REFRESH,
)


class StepError(RuntimeError):
    """A stage could not run.

    Attributes:
        retryable: whether trying again could plausibly succeed. An unreachable
            bucket is retryable. A video row that no longer exists is not, and
            retrying it only burns attempts and delays an operator finding out.
    """

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        """Record the failure and whether it is worth repeating.

        Args:
            message: what went wrong. Never contains clinical content or a
                participant code — this string reaches logs and job rows.
            retryable: whether a retry could succeed.
        """
        super().__init__(message)
        self.retryable = retryable


@dataclass(frozen=True, slots=True)
class StepOutcome:
    """What one stage did.

    Attributes:
        stage: which stage produced this.
        status: the terminal status for the job row. ``CANCELLED`` means the
            stage correctly declined to run, which is not a failure and must not
            be reported as one.
        detail: a short non-clinical description, safe to log.
        payload: structured detail for the next stage and for tests.
    """

    stage: JobStage
    status: JobStatus
    detail: str
    payload: dict[str, object] = field(default_factory=dict)

    @property
    def succeeded(self) -> bool:
        """Whether the stage did its work.

        Returns:
            True only for a completed stage — a skipped one returns False.
        """
        return self.status is JobStatus.SUCCEEDED

    @classmethod
    def done(
        cls,
        stage: JobStage,
        detail: str,
        **payload: object,
    ) -> StepOutcome:
        """Build a successful outcome.

        Args:
            stage: which stage.
            detail: what it did.
            **payload: structured detail.

        Returns:
            The outcome.
        """
        return cls(stage=stage, status=JobStatus.SUCCEEDED, detail=detail, payload=payload)

    @classmethod
    def skipped(cls, stage: JobStage, reason: str, **payload: object) -> StepOutcome:
        """Build an outcome for a stage that correctly declined to run.

        Args:
            stage: which stage.
            reason: why it declined.
            **payload: structured detail.

        Returns:
            The outcome, marked cancelled rather than failed.
        """
        return cls(stage=stage, status=JobStatus.CANCELLED, detail=reason, payload=payload)


def load_video(session: Session, video_id: uuid.UUID) -> Video:
    """Fetch a recording, or fail in a way that will not be retried.

    Args:
        session: the open transaction.
        video_id: which recording.

    Returns:
        The video row.

    Raises:
        StepError: if the row is gone — deleted by a retention purge, most
            likely, which no amount of retrying will undo.
    """
    video = session.get(Video, video_id)
    if video is None:
        message = "the recording no longer exists"
        raise StepError(message, retryable=False)
    return video


def claim_job(
    session: Session,
    *,
    video_id: uuid.UUID,
    stage: JobStage,
    task_id: str | None,
) -> AnalysisJob | None:
    """Mark this stage's job row as running.

    Matched on the Celery task id where there is one, because the API records it
    when it enqueues the chain and that is the only unambiguous link between a
    running task and its row. A worker started by hand has no such id, so it
    falls back to the oldest queued row for this video and stage.

    Args:
        session: the open transaction.
        video_id: which recording.
        stage: which stage.
        task_id: the Celery task id, when running under Celery.

    Returns:
        The claimed row, or ``None`` if there is none — which happens when a
        stage is run outside the API's chain, and is not an error.
    """
    job: AnalysisJob | None = None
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
                AnalysisJob.status == JobStatus.QUEUED,
            )
            .order_by(AnalysisJob.queued_at)
            .limit(1)
        ).first()
    if job is None:
        return None

    job.status = JobStatus.RUNNING
    job.started_at = datetime.now(UTC)
    # Counted on the way in, not on failure: a task killed hard never reaches a
    # failure handler, and an attempt that vanished is the one worth seeing.
    job.attempts += 1
    return job


def finish_job(job: AnalysisJob | None, outcome: StepOutcome) -> None:
    """Close out a job row.

    Args:
        job: the row, or ``None`` when the stage ran outside a chain.
        outcome: what the stage did.
    """
    if job is None:
        return
    job.status = outcome.status
    job.finished_at = datetime.now(UTC)
    # `error` carries the reason a stage stopped, including a clean skip. A row
    # that says only "cancelled" leaves an operator guessing which of several
    # reasons applied.
    job.error = None if outcome.succeeded else outcome.detail


def fail_job(job: AnalysisJob | None, message: str) -> None:
    """Record a stage that raised.

    Args:
        job: the row, or ``None``.
        message: the non-clinical failure description.
    """
    if job is None:
        return
    job.status = JobStatus.FAILED
    job.finished_at = datetime.now(UTC)
    job.error = message


def blocking_reason(session: Session, video: Video, stage: JobStage) -> str | None:
    """Why this stage should not run, if it should not.

    Args:
        session: the open transaction.
        video: the recording.
        stage: the stage about to run.

    Returns:
        A short reason, or ``None`` when the stage may proceed.
    """
    if stage is JobStage.QC:
        # Quality control is the head of the chain; nothing precedes it.
        return None

    if video.status is VideoStatus.QC_FAILED:
        return "quality_control_failed"
    if video.rerecord_requested:
        return "rerecord_requested"

    earlier = STAGE_ORDER[: STAGE_ORDER.index(stage)]
    failed = session.scalars(
        sa.select(AnalysisJob.stage).where(
            AnalysisJob.video_id == video.id,
            AnalysisJob.stage.in_(earlier),
            AnalysisJob.status.in_([JobStatus.FAILED, JobStatus.CANCELLED]),
        )
    ).all()
    if failed:
        return "earlier_stage_did_not_complete"
    return None
