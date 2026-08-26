"""Stage one: automatic video quality control.

Every declared quality dimension is stored, including the ones that passed and
the ones that did not apply. A missing dimension reads as "not checked", which
looks identical to "checked and fine" on a screen and means something entirely
different to a clinician deciding whether to ask a family to record again.

**A quality failure is not an error.** It is a normal, expected clinical result:
the recording cannot support a rating, so the parent is asked for another one.
It is recorded as a completed stage with a failed outcome, never as a task
failure, and it is never retried — retrying would re-analyse the same bytes and
reach the same conclusion.
"""

from __future__ import annotations

import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Session

from lumasense_api.db.models import Notification, ParticipantGuardian, QcResult, Video
from lumasense_api.push import MESSAGE_KEYS, PushMessage, get_push_sender
from lumasense_shared import RERECORD_MESSAGE
from lumasense_shared.generated.constants import (
    AnalysisMode,
    JobStage,
    NotificationType,
    VideoStatus,
)
from lumasense_worker.steps.base import StepError, StepOutcome, load_video
from lumasense_worker.steps.clinical import analysis_request, profile_of, require_baseline
from lumasense_worker.steps.provider import analysis_provider
from lumasense_worker.storage import fetched_video


def run_quality_control(session: Session, video_id: uuid.UUID) -> StepOutcome:
    """Run quality control over one recording and store the result.

    Args:
        session: the open transaction.
        video_id: which recording.

    Returns:
        The outcome. A quality failure returns a *successful* stage carrying
        ``passed=False``: the stage did its job, and what it found was that the
        recording is unusable.

    Raises:
        StepError: if the recording cannot be analysed at all — nothing
            uploaded, no clinical baseline, or the object cannot be fetched.
    """
    video = load_video(session, video_id)
    if not video.object_key:
        message = "nothing has been uploaded for this recording"
        raise StepError(message, retryable=False)

    participant = video.session.participant
    baseline = require_baseline(participant)
    provider = analysis_provider()

    with fetched_video(video.id, video.object_key) as local_path:
        report = provider.run_qc(
            analysis_request(
                video,
                participant.participant_code,
                profile_of(baseline),
                local_path,
            )
        )

    # Replace rather than accumulate. A re-run supersedes its predecessor, and
    # two quality verdicts for one recording is a question nobody can answer.
    session.execute(sa.delete(QcResult).where(QcResult.video_id == video.id))
    session.add(
        QcResult(
            video_id=video.id,
            overall_pass=report.overall_pass,
            dimensions=[result.model_dump(mode="json") for result in report.dimensions],
            failure_reasons=list(report.failure_reasons),
            parent_hints=list(report.parent_hints),
            mode=AnalysisMode(provider.mode),
            analysed_at=report.analysed_at,
        )
    )

    if report.overall_pass:
        # Still PROCESSING: detection has not run yet. Marking it processed here
        # would tell a clinician the recording is done when no features exist.
        video.status = VideoStatus.PROCESSING
        return StepOutcome.done(JobStage.QC, "quality control passed", passed=True)

    _request_rerecord(session, video)
    return StepOutcome.done(
        JobStage.QC,
        "quality control failed; a re-record was requested",
        passed=False,
        failure_reasons=list(report.failure_reasons),
    )


def _request_rerecord(session: Session, video: Video) -> None:
    """Mark a recording unusable and tell the family.

    Args:
        session: the open transaction.
        video: the recording that failed.
    """
    video.status = VideoStatus.QC_FAILED
    video.rerecord_requested = True
    # The verbatim spec string (build spec 2.9). Never reworded, and never
    # extended with what the child did or did not do — this is about the
    # recording, and a parent should not read it as being about their child.
    video.rerecord_reason = RERECORD_MESSAGE

    guardians = session.scalars(
        sa.select(ParticipantGuardian).where(
            ParticipantGuardian.participant_id == video.session.participant_id
        )
    ).all()

    for guardian in guardians:
        # The durable record. Push is a nudge that may never arrive — a phone is
        # off, a token is stale — so the thing a parent can come back to has to
        # exist in the database first.
        session.add(
            Notification(
                user_id=guardian.user_id,
                type=NotificationType.RERECORD,
                payload={"activity": str(video.activity)},
            )
        )
        # Carries no clinical content: this text can land on a lock screen that
        # someone other than the parent is looking at.
        get_push_sender().send(
            PushMessage(
                device_token="",
                message_key=MESSAGE_KEYS[NotificationType.RERECORD],
                params={"activity": str(video.activity)},
            )
        )
