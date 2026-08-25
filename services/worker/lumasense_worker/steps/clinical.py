"""Turning stored rows into the contracts the pipeline and the models expect.

The database and the analysis packages describe the same clinical facts in
different shapes: one is a table, the other a validated payload. This module is
the single crossing between them, so a field that gets added to the baseline has
one place to be threaded through rather than four.

The conversion is deliberately strict. A participant with no clinical baseline
cannot be analysed at all — not analysed with defaults, not analysed with the
permissive profile. Every capability flag defaults to "able" in
:class:`~lumasense_shared.masking.CapabilityProfile`, which is the safe default
for a *test fixture* and precisely the wrong one for a real child: it would
unmask every domain and score a child zero on behaviours they cannot physically
perform (build spec 2.6).
"""

from __future__ import annotations

from pathlib import Path

from lumasense_api.db.models import ClinicalBaseline as BaselineRow
from lumasense_api.db.models import Participant, Video
from lumasense_pipeline import AnalysisRequest, VideoRef
from lumasense_shared.generated.constants import CurrentCommunicationMode
from lumasense_shared.masking import CapabilityProfile
from lumasense_shared.schemas import CapabilityFlagSet
from lumasense_shared.schemas.clinical import ClinicalBaseline as BaselinePayload
from lumasense_worker.steps.base import StepError


def require_baseline(participant: Participant) -> BaselineRow:
    """Return the participant's clinical baseline, or refuse to proceed.

    Args:
        participant: the participant row.

    Returns:
        The baseline.

    Raises:
        StepError: if no baseline exists. Not retryable: this is waiting on a
            clinician to complete an assessment, and repeating the task will not
            make one appear.
    """
    baseline = participant.baseline
    if baseline is None:
        message = "the participant has no clinical baseline, so masking cannot be applied"
        raise StepError(message, retryable=False)
    return baseline


def flags_of(baseline: BaselineRow) -> CapabilityFlagSet:
    """Read the six safeguard flags off a baseline row.

    Args:
        baseline: the stored baseline.

    Returns:
        The flag set.
    """
    return CapabilityFlagSet(
        pointing_possible=baseline.pointing_possible,
        reaching_possible=baseline.reaching_possible,
        upper_limb_restricted=baseline.upper_limb_restricted,
        vision_adequate=baseline.vision_adequate,
        hearing_adequate=baseline.hearing_adequate,
        uses_aac=baseline.uses_aac,
    )


def profile_of(baseline: BaselineRow) -> CapabilityProfile:
    """Build the masking profile for a participant.

    Args:
        baseline: the stored baseline.

    Returns:
        The capability profile the pipeline masks against.
    """
    return flags_of(baseline).to_profile()


def baseline_payload(baseline: BaselineRow) -> BaselinePayload:
    """Convert a stored baseline into the validated payload the models take.

    Args:
        baseline: the stored baseline.

    Returns:
        The payload.

    Raises:
        StepError: if the stored row does not validate — a baseline written
            before a constraint existed, for instance. Not retryable.
    """
    try:
        return BaselinePayload(
            age_months=baseline.age_months,
            diagnosis_group=baseline.diagnosis_group,
            developmental_level=baseline.developmental_level,
            motor_status=baseline.motor_status,
            upper_limb_functional_status=baseline.upper_limb_functional_status,
            hearing_status=baseline.hearing_status,
            vision_status=baseline.vision_status,
            current_communication_mode=tuple(
                CurrentCommunicationMode(mode) for mode in baseline.current_communication_mode
            ),
            aac_use_access=baseline.aac_use_access,
            capability_flags=flags_of(baseline),
            assessed_at=baseline.assessed_at,
        )
    except ValueError as error:
        message = "the stored clinical baseline is not valid"
        raise StepError(message, retryable=False) from error


def analysis_request(
    video: Video,
    participant_code: str,
    capabilities: CapabilityProfile,
    local_path: Path | None = None,
) -> AnalysisRequest:
    """Build the pipeline's request for one recording.

    Args:
        video: the recording row.
        participant_code: the pseudonymous code. No direct identifier is ever
            handed to the pipeline.
        capabilities: the masking profile.
        local_path: where the file was fetched to, when it has been fetched.

    Returns:
        The request.
    """
    return AnalysisRequest(
        video=VideoRef(
            video_id=str(video.id),
            participant_code=participant_code,
            activity=video.activity,
            path=local_path,
            object_key=video.object_key,
            duration_s=video.duration_s,
            width=_dimension(video.resolution, 0),
            height=_dimension(video.resolution, 1),
            fps=video.fps,
        ),
        capabilities=capabilities,
    )


def _dimension(resolution: str | None, index: int) -> int | None:
    """Pull one side out of a stored ``WIDTHxHEIGHT`` string.

    Args:
        resolution: the stored value, or ``None``.
        index: 0 for width, 1 for height.

    Returns:
        The dimension, or ``None`` when it was not recorded or does not parse.
        Unparseable is reported as absent rather than guessed: quality control
        treats an absent dimension as "not measured", which is true, where a
        guess would be a measurement nobody made.
    """
    if not resolution:
        return None
    parts = resolution.lower().split("x")
    if len(parts) != 2:
        return None
    try:
        return int(parts[index])
    except ValueError:
        return None
