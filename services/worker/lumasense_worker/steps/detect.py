"""Stage two: behavioural feature extraction.

Runs only on a recording that passed quality control. That check is repeated
here rather than trusted from the chain, because a Celery chain of immutable
signatures does not stop when a stage decides the work should not continue —
every later task still gets its ``video_id`` and runs.

What is stored is a **versioned** feature set. When the extractor changes, older
vectors stay readable under the version they were computed with, so a model
trained on last quarter's features can still be scored against them.

Masked features are recorded by name and stored as an explicit null, never as
zero. A zero is a measurement; a null is the absence of one. The distinction is
the whole safeguard (build spec 2.6), and it has to survive being written to a
database, not just being computed.
"""

from __future__ import annotations

import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Session

from lumasense_api.db.models import FeatureVector, QcResult
from lumasense_shared.generated.constants import AnalysisMode, JobStage, VideoStatus
from lumasense_worker.steps.base import (
    StepError,
    StepOutcome,
    blocking_reason,
    load_video,
)
from lumasense_worker.steps.clinical import analysis_request, profile_of, require_baseline
from lumasense_worker.steps.provider import analysis_provider
from lumasense_worker.storage import fetched_video


def run_detection(session: Session, video_id: uuid.UUID) -> StepOutcome:
    """Extract behavioural features from one recording.

    Args:
        session: the open transaction.
        video_id: which recording.

    Returns:
        The outcome, skipped when quality control did not clear this recording.

    Raises:
        StepError: if the recording cannot be analysed.
    """
    video = load_video(session, video_id)

    blocked = blocking_reason(session, video, JobStage.DETECT)
    if blocked is not None:
        return StepOutcome.skipped(JobStage.DETECT, blocked)

    qc = session.scalars(sa.select(QcResult).where(QcResult.video_id == video.id)).first()
    if qc is None:
        message = "quality control has not run for this recording"
        raise StepError(message, retryable=False)
    if not qc.overall_pass:
        # Reached when the QC row says failed but the video row was not updated
        # — a partially applied transaction, or a hand-edited row. Declining is
        # right either way: the stored verdict is that the footage is unusable.
        return StepOutcome.skipped(JobStage.DETECT, "quality_control_failed")

    participant = video.session.participant
    baseline = require_baseline(participant)
    provider = analysis_provider()

    with fetched_video(video.id, video.object_key or "") as local_path:
        features = provider.extract_features(
            analysis_request(
                video,
                participant.participant_code,
                profile_of(baseline),
                local_path,
            )
        )

    # Superseded, not duplicated: the table is unique on
    # (video_id, feature_set_version), and a re-run of the same extractor
    # replaces what it produced last time.
    session.execute(
        sa.delete(FeatureVector).where(
            FeatureVector.video_id == video.id,
            FeatureVector.feature_set_version == features.schema_version,
        )
    )
    session.add(
        FeatureVector(
            video_id=video.id,
            feature_set_version=features.schema_version,
            # Written exactly as the extractor produced it. A masked key is
            # present with an explicit null - the feature is declared, its value
            # is unknown - and `masked_feature_keys` says which. Coercing that
            # null to a number at any point in this chain is the failure the
            # whole safeguard exists to prevent.
            values=dict(features.values),
            masked_feature_keys=list(features.masked_keys),
            mode=AnalysisMode(provider.mode),
            computed_at=features.extracted_at,
        )
    )

    video.status = VideoStatus.PROCESSED
    return StepOutcome.done(
        JobStage.DETECT,
        "features extracted",
        feature_count=len(features.values),
        masked_count=len(features.masked_keys),
        feature_set_version=features.schema_version,
    )
