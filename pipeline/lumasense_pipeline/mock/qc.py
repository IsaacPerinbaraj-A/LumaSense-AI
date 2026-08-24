"""Generate deterministic mock QC reports (build spec 2.9).

Every declared QC dimension appears in every report, whether it passed, failed,
warned or did not apply — the SLP workspace renders the complete breakdown, and a
silently omitted dimension would read as "not checked".

Outcomes are driven by the recording-quality latent and by the requested
scenario, so a fixture can ask for a specific blocking failure and get exactly
that one.
"""

from __future__ import annotations

from lumasense_shared import ACTIVITIES, QC_DIMENSIONS, Activity, QcOutcome, QcSeverity
from lumasense_shared.masking import CapabilityProfile
from lumasense_shared.schemas import QcDimensionResult, QcReport

from ..contracts import VideoRef
from .rng import DeterministicRng, RecordingQuality, clamp, seed_from
from .scenarios import Scenario

#: Which quality latent drives which dimension. Dimensions absent from this map
#: are derived from the overall score.
_DIMENSION_QUALITY: dict[str, str] = {
    "lighting": "lighting",
    "excessive_movement": "stability",
    "background_activity": "stability",
    "child_detected": "framing",
    "face_visible": "framing",
    "body_visible": "framing",
    "hands_visible": "framing",
    "parent_visible": "framing",
    "audio_available": "audio",
    "background_noise": "noise",
    "multiple_speakers": "noise",
}

#: Below this quality score a dimension fails; below the warn threshold it warns.
_FAIL_BELOW = 0.30
_WARN_BELOW = 0.55


def generate_qc_report(
    video: VideoRef,
    capabilities: CapabilityProfile,
    quality: RecordingQuality,
    scenario: Scenario,
) -> QcReport:
    """Build a complete mock QC report for one recording.

    Args:
        video: the recording, including any container metadata already known.
        capabilities: used to soften the hands-visible dimension for a child
            whose upper-limb movement is restricted.
        quality: the recording-quality latent.
        scenario: may force specific dimensions to fail or warn.

    Returns:
        A validated report covering every declared QC dimension.
    """
    rng = DeterministicRng(seed_from("qc", video.video_id))
    activity_info = ACTIVITIES[video.activity]
    results: list[QcDimensionResult] = []

    for dimension, info in QC_DIMENSIONS.items():
        key = dimension.value

        if key in scenario.failing_dimensions:
            results.append(_failed(dimension, key, video, activity_info.min_duration_s))
            continue
        if key in scenario.warning_dimensions:
            results.append(
                QcDimensionResult(
                    dimension=dimension,
                    outcome=QcOutcome.WARN,
                    measured_value=round(rng.uniform(0.35, 0.54), 3),
                    detail=info.failure_reason,
                )
            )
            continue

        outcome, measured = _derive(
            key=key,
            video=video,
            activity=video.activity,
            capabilities=capabilities,
            quality=quality,
            scenario=scenario,
            rng=rng,
        )
        results.append(
            QcDimensionResult(
                dimension=dimension,
                outcome=outcome,
                measured_value=measured,
                detail=info.failure_reason if outcome is not QcOutcome.PASS else None,
            )
        )

    return QcReport(
        activity=video.activity,
        dimensions=tuple(results),
        analyser_version="qc-mock-v1",
    )


def _failed(
    dimension: object,
    key: str,
    video: VideoRef,
    min_duration_s: int,
) -> QcDimensionResult:
    """Build a forced failure, with a measurement consistent with the reason."""
    measured: float | bool
    if key == "orientation":
        measured = False
    elif key == "duration":
        measured = round(min_duration_s * 0.4, 1)
    elif key in {"integrity", "audio_available"}:
        measured = False
    else:
        measured = 0.12
    del video
    return QcDimensionResult(
        dimension=dimension,  # type: ignore[arg-type]
        outcome=QcOutcome.FAIL,
        measured_value=measured,
        detail=QC_DIMENSIONS[dimension].failure_reason,  # type: ignore[index]
    )


def _derive(
    *,
    key: str,
    video: VideoRef,
    activity: Activity,
    capabilities: CapabilityProfile,
    quality: RecordingQuality,
    scenario: Scenario,
    rng: DeterministicRng,
) -> tuple[QcOutcome, float | bool | None]:
    """Derive one dimension's outcome from the recording metadata and quality."""
    activity_info = ACTIVITIES[activity]

    # --- dimensions decided by container metadata, not by image quality -------
    if key == "orientation":
        landscape = video.is_landscape if video.is_landscape is not None else True
        return (QcOutcome.PASS if landscape else QcOutcome.FAIL), landscape

    if key == "duration":
        duration = (
            video.duration_s
            if video.duration_s is not None
            else float(activity_info.target_duration_s)
        )
        within = activity_info.min_duration_s <= duration <= activity_info.max_duration_s
        return (QcOutcome.PASS if within else QcOutcome.FAIL), round(duration, 1)

    if key == "integrity":
        return QcOutcome.PASS, True

    if key == "resolution":
        height = video.height if video.height is not None else 1080
        return (QcOutcome.PASS if height >= 1080 else QcOutcome.WARN), float(height)

    if key == "frame_rate":
        fps = video.fps if video.fps is not None else 30.0
        return (QcOutcome.PASS if 25.0 <= fps <= 35.0 else QcOutcome.WARN), round(fps, 1)

    # --- dimensions that may not apply to this activity ----------------------
    if key == "hands_visible" and not activity_info.hands_visible_required:
        return QcOutcome.NOT_APPLICABLE, None

    if key == "audio_available":
        if not activity_info.audio_required:
            return QcOutcome.NOT_APPLICABLE, None
        has_audio = video.has_audio if video.has_audio is not None else True
        return (QcOutcome.PASS if has_audio else QcOutcome.FAIL), has_audio

    # --- dimensions derived from the quality latent ---------------------------
    source = _DIMENSION_QUALITY.get(key)
    score = getattr(quality, source) if source is not None else quality.overall
    score = clamp(score * scenario.quality_scale + rng.normal(0.0, 0.04), 0.0, 1.0)
    score = max(score, scenario.quality_floor)

    severity = QC_DIMENSIONS[next(d for d in QC_DIMENSIONS if d.value == key)].severity

    # A child whose upper-limb movement is restricted must never fail a QC check
    # for not showing their hands (build spec 2.6). The dimension is recorded,
    # but downgraded to advisory.
    if key == "hands_visible" and capabilities.upper_limb_restricted:
        return (QcOutcome.PASS if score >= _WARN_BELOW else QcOutcome.WARN), round(score, 3)

    if score < _FAIL_BELOW:
        return (QcOutcome.FAIL if severity is QcSeverity.BLOCKING else QcOutcome.WARN), round(
            score, 3
        )
    if score < _WARN_BELOW:
        return QcOutcome.WARN, round(score, 3)
    return QcOutcome.PASS, round(score, 3)
