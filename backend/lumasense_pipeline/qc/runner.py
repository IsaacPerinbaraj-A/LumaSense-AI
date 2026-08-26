"""Automatic video quality control policy (build spec 2.9).

Pure Python: the thresholds and the pass/fail decision live here, separately from
the measurement code, so the policy is unit-testable on the dev laptop and is
identical whichever provider produced the measurements.

Every declared dimension appears in every report, including ones that did not
apply. The SLP workspace renders the complete breakdown, and an omitted dimension
would read as "not checked" rather than "not applicable".
"""

from __future__ import annotations

from dataclasses import dataclass

from lumasense_shared import ACTIVITIES, QC_DIMENSIONS, Activity, QcOutcome, QcSeverity
from lumasense_shared.masking import CapabilityProfile
from lumasense_shared.schemas import QcDimensionResult, QcReport

#: Proportion of sampled frames in which the child must be detected.
MIN_CHILD_DETECTED_RATIO = 0.60

#: Proportion of sampled frames in which the child's face must be visible.
#: Lower than child detection because a child at play looks away often; the
#: threshold asks whether gaze and head pose are measurable at all.
MIN_FACE_VISIBLE_RATIO = 0.35

#: Proportion of sampled frames in which the child's upper body must be visible.
MIN_BODY_VISIBLE_RATIO = 0.55

#: Proportion of frames in which hands must be visible, when the activity needs them.
MIN_HANDS_VISIBLE_RATIO = 0.30

#: Proportion of frames in which the parent should be visible. Advisory only.
MIN_PARENT_VISIBLE_RATIO = 0.30

#: Below this luminance/backlight score the recording is too dark to analyse.
MIN_LIGHTING_SCORE = 0.30

#: Below this stability score the camera moved too much.
MIN_STABILITY_SCORE = 0.35

#: Below this score the background carries distracting activity. Advisory only.
MIN_BACKGROUND_QUIET_SCORE = 0.40

#: Below this signal-to-noise score vocalization detection degrades. Advisory only.
MIN_AUDIO_SNR_SCORE = 0.35

#: More than this many speakers affects vocal turn-taking measures. Advisory only.
MAX_SPEAKERS = 2

#: Frame-rate band treated as "approximately 30 fps".
FPS_MIN, FPS_MAX = 25.0, 35.0

#: Minimum frame height before the resolution warning fires.
MIN_HEIGHT_PX = 1080


@dataclass(frozen=True, slots=True)
class QcMeasurements:
    """Everything the QC policy needs, measured from one recording.

    Filled by the real provider from ffprobe and the detection pass. Kept
    separate from the policy so the thresholds can be reviewed and tested without
    a video file.
    """

    is_landscape: bool
    duration_s: float
    height_px: int
    fps: float
    is_truncated: bool
    child_detected_ratio: float
    face_visible_ratio: float
    body_visible_ratio: float
    hands_visible_ratio: float
    parent_visible_ratio: float
    lighting_score: float
    stability_score: float
    background_quiet_score: float
    has_audio: bool
    audio_snr_score: float
    speaker_count: int


def build_report(
    activity: Activity,
    measurements: QcMeasurements,
    capabilities: CapabilityProfile,
    analyser_version: str = "qc-v1",
) -> QcReport:
    """Apply the QC policy and return a complete report.

    Args:
        activity: which activity the recording is, for its duration window and
            whether hands and audio are required.
        measurements: what was measured.
        capabilities: used to soften the hands-visible dimension for a child whose
            upper-limb movement is restricted.
        analyser_version: recorded on the report.

    Returns:
        A report covering every declared QC dimension.
    """
    info = ACTIVITIES[activity]
    results: list[QcDimensionResult] = []

    for dimension in QC_DIMENSIONS:
        outcome, measured = _evaluate(
            key=dimension.value,
            activity_min_s=info.min_duration_s,
            activity_max_s=info.max_duration_s,
            hands_required=info.hands_visible_required,
            audio_required=info.audio_required,
            measurements=measurements,
            capabilities=capabilities,
        )
        detail = QC_DIMENSIONS[dimension].failure_reason if outcome is not QcOutcome.PASS else None
        results.append(
            QcDimensionResult(
                dimension=dimension,
                outcome=outcome,
                measured_value=measured,
                detail=detail,
            )
        )

    return QcReport(
        activity=activity,
        dimensions=tuple(results),
        analyser_version=analyser_version,
    )


def _evaluate(
    *,
    key: str,
    activity_min_s: int,
    activity_max_s: int,
    hands_required: bool,
    audio_required: bool,
    measurements: QcMeasurements,
    capabilities: CapabilityProfile,
) -> tuple[QcOutcome, float | bool | None]:
    """Decide one dimension's outcome."""
    m = measurements

    if key == "orientation":
        return (QcOutcome.PASS if m.is_landscape else QcOutcome.FAIL), m.is_landscape

    if key == "duration":
        within = activity_min_s <= m.duration_s <= activity_max_s
        return (QcOutcome.PASS if within else QcOutcome.FAIL), round(m.duration_s, 1)

    if key == "integrity":
        return (QcOutcome.FAIL if m.is_truncated else QcOutcome.PASS), not m.is_truncated

    if key == "resolution":
        ok = m.height_px >= MIN_HEIGHT_PX
        return (QcOutcome.PASS if ok else QcOutcome.WARN), float(m.height_px)

    if key == "frame_rate":
        ok = FPS_MIN <= m.fps <= FPS_MAX
        return (QcOutcome.PASS if ok else QcOutcome.WARN), round(m.fps, 1)

    if key == "child_detected":
        return _threshold(m.child_detected_ratio, MIN_CHILD_DETECTED_RATIO, QcSeverity.BLOCKING)

    if key == "face_visible":
        return _threshold(m.face_visible_ratio, MIN_FACE_VISIBLE_RATIO, QcSeverity.BLOCKING)

    if key == "body_visible":
        return _threshold(m.body_visible_ratio, MIN_BODY_VISIBLE_RATIO, QcSeverity.BLOCKING)

    if key == "hands_visible":
        if not hands_required:
            return QcOutcome.NOT_APPLICABLE, None
        # A child whose upper-limb movement is restricted must never fail QC for
        # not showing their hands (build spec 2.6). The dimension is still
        # measured and displayed, but downgraded to advisory.
        severity = QcSeverity.WARNING if capabilities.upper_limb_restricted else QcSeverity.BLOCKING
        return _threshold(m.hands_visible_ratio, MIN_HANDS_VISIBLE_RATIO, severity)

    if key == "parent_visible":
        return _threshold(m.parent_visible_ratio, MIN_PARENT_VISIBLE_RATIO, QcSeverity.WARNING)

    if key == "lighting":
        return _threshold(m.lighting_score, MIN_LIGHTING_SCORE, QcSeverity.BLOCKING)

    if key == "excessive_movement":
        return _threshold(m.stability_score, MIN_STABILITY_SCORE, QcSeverity.BLOCKING)

    if key == "background_activity":
        return _threshold(m.background_quiet_score, MIN_BACKGROUND_QUIET_SCORE, QcSeverity.WARNING)

    if key == "audio_available":
        if not audio_required:
            return QcOutcome.NOT_APPLICABLE, None
        return (QcOutcome.PASS if m.has_audio else QcOutcome.FAIL), m.has_audio

    if key == "background_noise":
        return _threshold(m.audio_snr_score, MIN_AUDIO_SNR_SCORE, QcSeverity.WARNING)

    if key == "multiple_speakers":
        ok = m.speaker_count <= MAX_SPEAKERS
        return (QcOutcome.PASS if ok else QcOutcome.WARN), float(m.speaker_count)

    raise KeyError(f"no QC policy implemented for dimension {key!r}")


def _threshold(
    value: float,
    minimum: float,
    severity: QcSeverity,
) -> tuple[QcOutcome, float]:
    """Compare a score against its threshold.

    A score below the threshold fails when the dimension blocks, and warns when it
    is advisory. A score within 25% above the threshold warns either way, so a
    marginal recording is flagged to the SLP before it degrades into a failure on
    the next session.
    """
    if value < minimum:
        return (QcOutcome.FAIL if severity is QcSeverity.BLOCKING else QcOutcome.WARN), round(
            value, 3
        )
    if value < minimum * 1.25:
        return QcOutcome.WARN, round(value, 3)
    return QcOutcome.PASS, round(value, 3)
