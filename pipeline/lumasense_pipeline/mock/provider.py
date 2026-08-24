"""The mock ``AnalysisProvider`` (build spec 1.4).

Deterministic, realistic fake output from fixtures, with **no heavy import at
all** - no torch, no OpenCV, no MediaPipe, no model weights. This is what lets
the whole system run end-to-end on a CPU-only laptop: app to upload to pipeline
to profile to prediction to report to dashboard, with QC passing and failing
realistically along the way.

It obeys the same three rules the real provider does. Capability masking in
particular runs through the identical shared code path, so mock mode cannot
accidentally report a behaviour the child could not physically demonstrate.
"""

from __future__ import annotations

import time

from lumasense_shared import ACTIVITIES, AnalysisMode
from lumasense_shared.schemas import BehaviouralFeatureSet, QcReport

from ..config import PipelineConfig
from ..contracts import AnalysisDiagnostics, AnalysisRequest
from .generator import generate_raw_features
from .qc import generate_qc_report
from .rng import ChildProfile, RecordingQuality
from .scenarios import resolve_scenario


class MockAnalysisProvider:
    """Produces deterministic clinical fixtures without touching a video file.

    The recording is never opened: ``video.path`` may be absent or point at
    nothing. That is deliberate - mock mode has to work in CI and on a laptop
    where no participant media exists, and must never be able to read real
    participant video by accident.
    """

    def __init__(self, config: PipelineConfig | None = None) -> None:
        self._config = config if config is not None else PipelineConfig()
        self._diagnostics = AnalysisDiagnostics(
            mode=AnalysisMode.MOCK.value,
            extractor_version=self._config.extractor_version,
        )

    @property
    def mode(self) -> AnalysisMode:
        """Always :attr:`AnalysisMode.MOCK`."""
        return AnalysisMode.MOCK

    @property
    def config(self) -> PipelineConfig:
        """The configuration this provider was built with."""
        return self._config

    def run_qc(self, request: AnalysisRequest) -> QcReport:
        """Produce a complete, deterministic QC report.

        Every declared dimension is present. Which ones fail is decided by the
        recording-quality latent, or forced by ``request.scenario``.
        """
        started = time.perf_counter()
        scenario = resolve_scenario(request.video.video_id, request.scenario)
        quality = RecordingQuality.for_video(request.video.video_id)

        report = generate_qc_report(
            video=request.video,
            capabilities=request.capabilities,
            quality=quality,
            scenario=scenario,
        )

        self._diagnostics = AnalysisDiagnostics(
            mode=AnalysisMode.MOCK.value,
            extractor_version=self._config.extractor_version,
            stages_run=("qc",),
            warnings=(f"mock scenario: {scenario.key}",),
            timings_s={"qc": round(time.perf_counter() - started, 6)},
        )
        return report

    def extract_features(self, request: AnalysisRequest) -> BehaviouralFeatureSet:
        """Produce a deterministic, capability-masked feature set.

        Values derive from a latent ability seeded by ``participant_code``, so a
        participant's five activities describe one coherent child, and from a
        recording-quality latent seeded by ``video_id``, so a badly filmed
        session surfaces less of that child's behaviour.
        """
        started = time.perf_counter()
        video = request.video
        scenario = resolve_scenario(video.video_id, request.scenario)
        child = ChildProfile.for_participant(video.participant_code)
        quality = RecordingQuality.for_video(video.video_id)

        analysed_duration_s = (
            video.duration_s
            if video.duration_s is not None
            else float(ACTIVITIES[video.activity].target_duration_s)
        )

        raw = generate_raw_features(
            activity=video.activity,
            child=child,
            quality=quality,
            scenario=scenario,
            video_id=video.video_id,
            analysed_duration_s=analysed_duration_s,
        )

        # from_raw applies the shared masking rule and validates against feature
        # schema v1, so mock output cannot violate build spec 2.6 or invent a key.
        features = BehaviouralFeatureSet.from_raw(
            activity=video.activity,
            raw_values=raw,
            profile=request.capabilities,
            extractor_version=self._config.extractor_version,
            mode=AnalysisMode.MOCK.value,
        )

        self._diagnostics = AnalysisDiagnostics(
            mode=AnalysisMode.MOCK.value,
            extractor_version=self._config.extractor_version,
            stages_run=("detect", "features"),
            warnings=(
                f"mock scenario: {scenario.key}",
                f"masked features: {len(features.masked_keys)}",
            ),
            timings_s={"detect": round(time.perf_counter() - started, 6)},
        )
        return features

    def diagnostics(self) -> AnalysisDiagnostics:
        """Detail about the most recent analysis."""
        return self._diagnostics
