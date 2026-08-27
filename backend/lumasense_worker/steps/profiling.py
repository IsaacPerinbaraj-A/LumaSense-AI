"""Stage three: the six-domain profile and the overall communication level.

Two rules shape this stage, and both exist to stop a profile being produced from
evidence that cannot support it.

**Wait for the session.** The chain runs per recording, but a profile describes a
whole five-activity session. Profiling after the first recording finishes would
produce a profile whose missing domains are reported as unsupported by the
evidence — true at that instant, wrong minutes later, and visible to a clinician
in between. So this stage runs only once every recording in the session has
reached a terminal state. A recording that failed quality control counts as
terminal: it is not coming back unless the family records again, and if they do,
that arrives as a new recording and re-triggers the chain.

**Refuse rather than thin out.** When too few activities produced features, the
model raises instead of returning a profile, and this stage stores nothing. The
workspace shows an empty state. A profile assembled from one usable recording
would be presented with exactly the same visual weight as one assembled from
five, and nothing on the screen would tell a clinician the difference.
"""

from __future__ import annotations

import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Session

from lumasense_api.db.models import (
    FeatureVector,
    ProfileDomainResult,
    ProfileResult,
    RecordingSession,
    Video,
)
from lumasense_ml import InsufficientEvidenceError, ProfileRequest, load_profile_bundle
from lumasense_shared.generated.constants import AnalysisMode, JobStage, VideoStatus
from lumasense_shared.schemas import BehaviouralFeatureSet
from lumasense_worker.settings import get_settings
from lumasense_worker.steps.base import (
    StepOutcome,
    blocking_reason,
    load_video,
)
from lumasense_worker.steps.clinical import baseline_payload, require_baseline

#: States that mean a recording is still on its way through the chain. A session
#: holding any of these is not ready to be profiled.
_IN_FLIGHT = (
    VideoStatus.UPLOADED,
    VideoStatus.QC_PENDING,
    VideoStatus.PROCESSING,
)


def run_profile(session: Session, video_id: uuid.UUID) -> StepOutcome:
    """Profile the recording session this video belongs to.

    Args:
        session: the open transaction.
        video_id: any recording in the session.

    Returns:
        The outcome. Skipped while other activities are still processing;
        successful-but-empty when the evidence cannot support a profile.

    Raises:
        StepError: if the participant has no clinical baseline.
    """
    video = load_video(session, video_id)

    blocked = blocking_reason(session, video, JobStage.PROFILE)
    if blocked is not None:
        return StepOutcome.skipped(JobStage.PROFILE, blocked)

    # Locked for the duration: five recordings finish at unpredictable times and
    # the last two can land together. Without this, two workers both see a
    # complete session and write two profiles for it.
    recording_session = session.get(
        RecordingSession,
        video.session_id,
        with_for_update=True,
    )
    if recording_session is None:
        return StepOutcome.skipped(JobStage.PROFILE, "recording_session_missing")

    in_flight = session.scalars(
        sa.select(sa.func.count())
        .select_from(Video)
        .where(
            Video.session_id == recording_session.id,
            Video.status.in_(_IN_FLIGHT),
            # A reserved slot carries status UPLOADED from the moment
            # create_upload writes the row, before any bytes exist. Counting
            # one as in flight makes the profile wait for an activity that will
            # never arrive — a family who abandoned one upload would silently
            # block every profile for that session. `size_bytes` is the marker
            # both upload_content and the tus hook write, and the same one the
            # dashboard and the participants list now count on.
            Video.size_bytes.is_not(None),
        )
    ).one()
    if in_flight:
        return StepOutcome.skipped(
            JobStage.PROFILE,
            "waiting_for_other_activities",
            still_processing=int(in_flight),
        )

    participant = recording_session.participant
    baseline = require_baseline(participant)
    feature_sets = _feature_sets_for(session, recording_session.id)

    model = load_profile_bundle(
        directory=get_settings().model_path,
        uses_aac=baseline.uses_aac,
    )

    try:
        result = model.profile(
            ProfileRequest(
                participant_code=participant.participant_code,
                feature_sets=feature_sets,
                baseline=baseline_payload(baseline),
                session_id=str(recording_session.id),
            )
        )
    except InsufficientEvidenceError as error:
        # A correct refusal, not a failure. Nothing is written, and the reason is
        # kept on the job row so an operator can see why the session has no
        # profile without having to reason it out from the recordings.
        return StepOutcome.done(
            JobStage.PROFILE,
            f"not enough evidence to profile: {error}",
            profiled=False,
            usable_activities=len(feature_sets),
        )

    _replace_profile(session, participant.id, recording_session.id)

    stored = ProfileResult(
        participant_id=participant.id,
        session_id=recording_session.id,
        overall_level=result.overall_level,
        overall_confidence=result.overall_confidence,
        overall_lower=(
            result.overall_uncertainty_band[0] if result.overall_uncertainty_band else None
        ),
        overall_upper=(
            result.overall_uncertainty_band[1] if result.overall_uncertainty_band else None
        ),
        # Snapshotted, not referenced. A baseline revised next month must not
        # retroactively change what this result was computed against.
        capability_flags=result.capability_flags.model_dump(mode="json"),
        model_version=result.model_version,
        mode=AnalysisMode(result.mode),
        # The verbatim disclaimer travels with the result into the database, so
        # a report rendered from the row cannot omit it (build spec 2.10).
        disclaimer=result.disclaimer,
    )
    session.add(stored)
    session.flush()

    for domain_result in result.domains:
        session.add(
            ProfileDomainResult(
                profile_id=stored.id,
                domain=domain_result.domain,
                rating=domain_result.rating,
                confidence=domain_result.confidence,
                unrated_reason=domain_result.unrated_reason,
                masked_by=[str(flag) for flag in domain_result.masked_by],
                masked_feature_keys=list(domain_result.masked_feature_keys),
                explanation=[
                    factor.model_dump(mode="json") for factor in domain_result.explanation
                ],
            )
        )

    masked = sum(1 for domain in result.domains if domain.unrated_reason is not None)
    return StepOutcome.done(
        JobStage.PROFILE,
        "profile stored",
        profiled=True,
        usable_activities=len(feature_sets),
        unrated_domains=masked,
        overall_level=result.overall_level,
    )


def _feature_sets_for(
    session: Session,
    recording_session_id: uuid.UUID,
) -> tuple[BehaviouralFeatureSet, ...]:
    """Rebuild this session's feature sets from stored vectors.

    ``masked_reasons`` is not reconstructed and does not need to be: the model
    recomputes masking from the participant's capability flags rather than
    trusting what the extractor recorded. That is deliberate belt-and-braces —
    whatever produced the features, the model never sees a value for a behaviour
    the child cannot physically perform.

    Args:
        session: the open transaction.
        recording_session_id: which session.

    Returns:
        One feature set per usable recording, in activity order.
    """
    rows = session.execute(
        sa.select(FeatureVector, Video)
        .join(Video, Video.id == FeatureVector.video_id)
        .where(
            Video.session_id == recording_session_id,
            Video.status == VideoStatus.PROCESSED,
        )
        .order_by(Video.activity, FeatureVector.created_at.desc())
    ).all()

    # Newest vector per activity. A re-recorded activity has two, and the older
    # one describes footage the clinician has already been told to replace.
    seen: set[str] = set()
    feature_sets: list[BehaviouralFeatureSet] = []
    for vector, video in rows:
        if str(video.activity) in seen:
            continue
        seen.add(str(video.activity))
        feature_sets.append(
            BehaviouralFeatureSet(
                activity=video.activity,
                schema_version=vector.feature_set_version,
                values=dict(vector.values),
                masked_keys=tuple(vector.masked_feature_keys),
                mode=str(vector.mode),
                extracted_at=vector.computed_at,
            )
        )
    return tuple(feature_sets)


def _replace_profile(
    session: Session,
    participant_id: uuid.UUID,
    recording_session_id: uuid.UUID,
) -> None:
    """Remove a previous profile for this session.

    A session has one current profile. Keeping the old one alongside the new
    leaves two answers to the same question with nothing to say which is
    current; the domain rows cascade away with it.

    Args:
        session: the open transaction.
        participant_id: whose profile.
        recording_session_id: which session.
    """
    session.execute(
        sa.delete(ProfileResult).where(
            ProfileResult.participant_id == participant_id,
            ProfileResult.session_id == recording_session_id,
        )
    )
