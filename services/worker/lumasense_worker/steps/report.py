"""Stage four: rendering any report that is waiting on this participant.

Only reports that were **asked for** and have not been produced are rendered — a
row with no stored PDF. A new analysis does not silently re-issue a report a
clinician has already downloaded and possibly discussed with a family: that
would change a document after it was handed over, with nothing on the screen to
say it had changed.

Nobody is notified from here. A report is generated for a clinician, and whether
a family receives it is a clinical decision made by the SLP, not a side effect of
a video finishing analysis.
"""

from __future__ import annotations

import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Session

from lumasense_api.db.models import Report
from lumasense_api.storage import get_storage
from lumasense_shared.generated.constants import JobStage
from lumasense_worker.report.render import content_digest, render_pdf
from lumasense_worker.report.snapshot import SnapshotUnavailableError, build_snapshot
from lumasense_worker.settings import get_settings
from lumasense_worker.steps.base import StepOutcome, blocking_reason, load_video

#: MIME type stored against the generated object.
PDF_CONTENT_TYPE = "application/pdf"


def report_object_key(participant_code: str, report_id: uuid.UUID) -> str:
    """Build the object key for a generated report.

    Keyed by report id rather than by participant and date: two reports for one
    participant on one day are ordinary, and a key that collided would overwrite
    the earlier one.

    Args:
        participant_code: the pseudonymous code.
        report_id: the report row's id.

    Returns:
        The object key.
    """
    return f"reports/{participant_code}/{report_id}.pdf"


def refresh_report(session: Session, video_id: uuid.UUID) -> StepOutcome:
    """Render any pending report for this recording's participant.

    Args:
        session: the open transaction.
        video_id: any recording belonging to the participant.

    Returns:
        The outcome. Skipped when no report was requested, or when there is
        nothing to report on yet.

    Raises:
        StepError: if the recording cannot be resolved.
    """
    video = load_video(session, video_id)

    blocked = blocking_reason(session, video, JobStage.REPORT_REFRESH)
    if blocked is not None:
        return StepOutcome.skipped(JobStage.REPORT_REFRESH, blocked)

    participant = video.session.participant
    pending = session.scalars(
        sa.select(Report)
        .where(
            Report.participant_id == participant.id,
            Report.object_key.is_(None),
        )
        .order_by(Report.created_at)
    ).all()
    if not pending:
        return StepOutcome.skipped(JobStage.REPORT_REFRESH, "no_report_requested")

    try:
        snapshot = build_snapshot(session, participant.id)
    except SnapshotUnavailableError as error:
        # The request stays pending. When a profile does exist, the next chain
        # picks it up — a request is not discarded because it arrived early.
        return StepOutcome.skipped(JobStage.REPORT_REFRESH, str(error))

    digest = content_digest(snapshot)
    storage = get_storage()
    scratch = get_settings().work_path / "reports"
    rendered = 0

    for report in pending:
        key = report_object_key(participant.participant_code, report.id)
        destination = scratch / f"{report.id}.pdf"
        try:
            render_pdf(snapshot, report.locale, destination)
            storage.upload(key, destination, PDF_CONTENT_TYPE)
        finally:
            # The PDF names a child's communication profile. It does not stay on
            # the worker's disk once it is in the store.
            destination.unlink(missing_ok=True)

        report.object_key = key
        report.content_digest = digest
        rendered += 1

    return StepOutcome.done(
        JobStage.REPORT_REFRESH,
        "reports rendered",
        rendered=rendered,
        content_digest=digest,
    )
