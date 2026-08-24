"""The real ``AnalysisProvider`` - the GPU pipeline (build spec 1.4, 3).

**Runs on the workspace PC only.** Never import this module on the dev laptop:
constructing the provider loads MediaPipe, L2CS-Net, SixDRepNet, YOLOX and the
audio models onto the GPU. The factory in ``lumasense_pipeline.provider`` imports
it lazily precisely so that mock mode never reaches this file.

The stage order is not arbitrary. Detection runs once and feeds both QC and
feature extraction, because the measurements QC needs - how often the child was
detected, how often their face was visible - are a by-product of the detection
pass. Running detection twice would double the GPU cost of every recording.
"""

from __future__ import annotations

import time
from itertools import pairwise
from typing import Any

from lumasense_shared import ACTIVITIES, AnalysisMode
from lumasense_shared.schemas import BehaviouralFeatureSet, QcReport

from ..config import PipelineConfig
from ..contracts import (
    AnalysisDiagnostics,
    AnalysisRequest,
    BehaviourEvent,
    DetectionTimeline,
    UndecodableVideoError,
)
from ..features import extract
from ..qc.runner import QcMeasurements, build_report


class RealAnalysisProvider:
    """Full GPU behavioural analysis.

    Detection results are cached per video id within one provider instance, so the
    worker's ``qc -> detect`` chain decodes and analyses each recording once.
    """

    def __init__(self, config: PipelineConfig) -> None:
        self._config = config
        self._cache: dict[str, tuple[DetectionTimeline, QcMeasurements]] = {}
        self._diagnostics = AnalysisDiagnostics(
            mode=AnalysisMode.REAL.value,
            extractor_version=config.extractor_version,
        )

    @property
    def mode(self) -> AnalysisMode:
        """Always :attr:`AnalysisMode.REAL`."""
        return AnalysisMode.REAL

    @property
    def config(self) -> PipelineConfig:
        """The configuration this provider was built with."""
        return self._config

    def run_qc(self, request: AnalysisRequest) -> QcReport:
        """Probe the recording, run detection, and apply the QC policy."""
        started = time.perf_counter()
        _, measurements = self._analyse(request)
        report = build_report(
            activity=request.video.activity,
            measurements=measurements,
            capabilities=request.capabilities,
            analyser_version=f"qc-{self._config.extractor_version}",
        )
        self._diagnostics = AnalysisDiagnostics(
            mode=AnalysisMode.REAL.value,
            extractor_version=self._config.extractor_version,
            stages_run=("probe", "decode", "detect", "qc"),
            timings_s={"qc": round(time.perf_counter() - started, 3)},
        )
        return report

    def extract_features(self, request: AnalysisRequest) -> BehaviouralFeatureSet:
        """Turn the detection timeline into a capability-masked feature set."""
        started = time.perf_counter()
        timeline, _ = self._analyse(request)
        raw = extract(request.video.activity, timeline)

        features = BehaviouralFeatureSet.from_raw(
            activity=request.video.activity,
            raw_values=dict(raw),
            profile=request.capabilities,
            extractor_version=self._config.extractor_version,
            mode=AnalysisMode.REAL.value,
        )
        self._diagnostics = AnalysisDiagnostics(
            mode=AnalysisMode.REAL.value,
            extractor_version=self._config.extractor_version,
            stages_run=("detect", "features"),
            warnings=(f"masked features: {len(features.masked_keys)}",),
            timings_s={"features": round(time.perf_counter() - started, 3)},
        )
        return features

    def diagnostics(self) -> AnalysisDiagnostics:
        """Detail about the most recent analysis."""
        return self._diagnostics

    # -- the detection pass ----------------------------------------------------

    def _analyse(self, request: AnalysisRequest) -> tuple[DetectionTimeline, QcMeasurements]:
        """Decode, detect and summarise one recording, caching the result."""
        video = request.video
        if video.video_id in self._cache:
            return self._cache[video.video_id]

        if video.path is None:
            raise UndecodableVideoError(
                f"real mode needs a local file for {video.video_id}; none was supplied"
            )

        # Heavy imports, all confined to this method's call tree.
        from .audio import AudioAnalyzer
        from .decoding import extract_audio, iter_frames, probe
        from .gaze import GazeEstimator, GazeFrame, HeadPoseEstimator
        from .gesture import FrameObservation, detect_alternating_gaze, recognise
        from .objects import ByteTrackTracker, ObjectDetector, assign_child_and_parent
        from .pose import PoseEstimator

        metadata = probe(video.path, self._config)
        frames_detected: list[Any] = []
        observations: list[FrameObservation] = []
        pose_frames: list[Any] = []

        with (
            PoseEstimator(self._config) as pose_estimator,
            HeadPoseEstimator(self._config) as head_estimator,
            GazeEstimator(self._config) as gaze_estimator,
            ObjectDetector(self._config) as detector,
            ByteTrackTracker(self._config.sampling.vision_fps) as tracker,
        ):
            for frame in iter_frames(video.path, self._config, metadata):
                height, width = frame.image.shape[:2]
                detections = tracker.update(
                    detector.detect(frame.image),
                    (height, width),
                    frame.timestamp_s,
                )
                frames_detected.append(detections)

                pose_frame = pose_estimator.process(frame.image, frame.timestamp_s)
                pose_frames.append(pose_frame)

                gaze_frame = GazeFrame(
                    timestamp_s=frame.timestamp_s,
                    head=head_estimator.estimate(frame.image),
                    gaze=gaze_estimator.estimate(frame.image),
                )
                observations.append(
                    FrameObservation(
                        timestamp_s=frame.timestamp_s,
                        child_pose=pose_frame,
                        child_gaze=gaze_frame,
                        detections=detections,
                        child_track=None,
                        parent_track=None,
                        frame_width=width,
                        frame_height=height,
                    )
                )

        child_id, parent_id = assign_child_and_parent(frames_detected)
        observations = [
            _with_tracks(observation, child_id, parent_id) for observation in observations
        ]

        events: list[BehaviourEvent] = recognise(observations)
        events.extend(detect_alternating_gaze(events))

        audio_analysis = None
        if metadata.has_audio:
            with AudioAnalyzer(self._config) as analyzer:
                audio_analysis = analyzer.analyse(
                    extract_audio(video.path, self._config),
                    self._config.sampling.audio_sample_rate_hz,
                )
                events.extend(_audio_events(audio_analysis))

        timeline = DetectionTimeline(
            events=tuple(sorted(events, key=lambda e: e.interval.start_s)),
            analysed_duration_s=metadata.duration_s,
            sampled_frames=len(observations),
            sampling_fps=self._config.sampling.vision_fps,
            child_track_coverage=_coverage(frames_detected, child_id),
            parent_track_coverage=_coverage(frames_detected, parent_id),
            audio_duration_s=audio_analysis.duration_s if audio_analysis else 0.0,
        )

        measurements = _measure(
            metadata=metadata,
            observations=observations,
            timeline=timeline,
            audio_analysis=audio_analysis,
            activity_target_s=ACTIVITIES[video.activity].target_duration_s,
        )

        self._cache[video.video_id] = (timeline, measurements)
        return timeline, measurements


def _with_tracks(observation: Any, child_id: int | None, parent_id: int | None) -> Any:
    """Attach the resolved child and parent tracks to a frame observation."""
    from dataclasses import replace

    child = next((t for t in observation.detections.people() if t.track_id == child_id), None)
    parent = next((t for t in observation.detections.people() if t.track_id == parent_id), None)
    return replace(observation, child_track=child, parent_track=parent)


def _coverage(frames: list[Any], track_id: int | None) -> float:
    """Proportion of frames in which a given track was present."""
    if not frames or track_id is None:
        return 0.0
    seen = sum(1 for frame in frames if any(t.track_id == track_id for t in frame.tracks))
    return round(seen / len(frames), 3)


def _audio_events(analysis: Any) -> list[BehaviourEvent]:
    """Convert voice segments into behaviour events on the shared timeline."""
    events: list[BehaviourEvent] = []
    for segment in analysis.segments:
        if segment.speaker == "parent":
            continue
        events.append(
            BehaviourEvent(
                kind="vocalization",
                interval=segment.interval,
                actor="child",
                confidence=segment.confidence,
            )
        )
        if segment.is_speech_like:
            events.append(
                BehaviourEvent(
                    kind="speech_like",
                    interval=segment.interval,
                    actor="child",
                    confidence=segment.confidence,
                )
            )
    for segment in analysis.response_vocalizations():
        events.append(
            BehaviourEvent(
                kind="response_vocalization",
                interval=segment.interval,
                actor="child",
            )
        )
    return events


def _measure(
    *,
    metadata: Any,
    observations: list[Any],
    timeline: DetectionTimeline,
    audio_analysis: Any,
    activity_target_s: int,
) -> QcMeasurements:
    """Summarise the detection pass into the measurements the QC policy needs."""
    total = max(1, len(observations))
    face_visible = sum(1 for o in observations if o.child_pose and o.child_pose.has_face)
    body_visible = sum(1 for o in observations if o.child_pose and o.child_pose.has_body)
    hands_visible = sum(1 for o in observations if o.child_pose and o.child_pose.has_hands)

    del activity_target_s

    return QcMeasurements(
        is_landscape=metadata.is_landscape,
        duration_s=metadata.duration_s,
        height_px=metadata.height,
        fps=metadata.fps,
        is_truncated=metadata.is_truncated,
        child_detected_ratio=timeline.child_track_coverage,
        face_visible_ratio=round(face_visible / total, 3),
        body_visible_ratio=round(body_visible / total, 3),
        hands_visible_ratio=round(hands_visible / total, 3),
        parent_visible_ratio=timeline.parent_track_coverage,
        lighting_score=_lighting_score(observations),
        stability_score=_stability_score(observations),
        background_quiet_score=_background_score(observations),
        has_audio=metadata.has_audio,
        audio_snr_score=audio_analysis.background_noise_score if audio_analysis else 0.0,
        speaker_count=audio_analysis.speaker_count if audio_analysis else 0,
    )


def _lighting_score(observations: list[Any]) -> float:
    """Score luminance adequacy across the recording.

    Detection rate is used as the proxy rather than raw pixel brightness: a
    correctly exposed but heavily backlit recording has fine average luminance and
    is still unusable, and what actually matters is whether the models could see
    the child.
    """
    if not observations:
        return 0.0
    detected = sum(1 for o in observations if o.child_pose and o.child_pose.has_body)
    return round(detected / len(observations), 3)


def _stability_score(observations: list[Any]) -> float:
    """Score camera stability from frame-to-frame movement of the child's box."""
    boxes = [o.child_track.box.centre for o in observations if o.child_track is not None]
    if len(boxes) < 2:
        return 0.0
    shifts = [((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 for a, b in pairwise(boxes)]
    mean_shift = sum(shifts) / len(shifts)
    # A stable tripod recording shows almost no centre drift between adjacent
    # sampled frames; hand-held recording shows a great deal.
    return float(round(max(0.0, 1.0 - min(1.0, mean_shift / 40.0)), 3))


def _background_score(observations: list[Any]) -> float:
    """Score background quiet from the number of extra people in frame."""
    if not observations:
        return 0.0
    busy = sum(1 for o in observations if len(o.detections.people()) > 2)
    return round(1.0 - busy / len(observations), 3)
