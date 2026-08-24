"""Value types passed across the pipeline boundary.

Deliberately free of any heavy dependency: a caller can describe a video, request
an analysis and read the result without importing OpenCV or torch. The clinical
result types themselves live in ``lumasense_shared.schemas`` and are shared with
the API and the ML layer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from lumasense_shared import Activity, ActivityPart, Domain
from lumasense_shared.masking import CapabilityProfile


class PipelineError(RuntimeError):
    """A recording could not be analysed."""


class UndecodableVideoError(PipelineError):
    """The video file is missing, truncated or not decodable."""


@dataclass(frozen=True, slots=True)
class VideoRef:
    """Identifies and describes one recording.

    ``participant_code`` matters beyond bookkeeping: the mock provider seeds a
    child's latent ability from it, so the same participant's five activities are
    internally consistent rather than five unrelated draws.

    Attributes:
        video_id: stable identifier, used as the deterministic mock seed.
        participant_code: pseudonymized code, for example ``MUL-0001``.
        activity: which of the five protocol activities this recording is.
        path: local filesystem path. Required in real mode.
        object_key: storage key, for provenance in the stored result.
        duration_s, width, height, fps, has_audio: container metadata, filled in
            by the QC probe when not supplied by the caller.
    """

    video_id: str
    participant_code: str
    activity: Activity
    path: Path | None = None
    object_key: str | None = None
    duration_s: float | None = None
    width: int | None = None
    height: int | None = None
    fps: float | None = None
    has_audio: bool | None = None

    @property
    def is_landscape(self) -> bool | None:
        """Whether the frame is wider than it is tall, or ``None`` if unknown."""
        if self.width is None or self.height is None:
            return None
        return self.width > self.height


@dataclass(frozen=True, slots=True)
class AnalysisRequest:
    """One unit of work for the pipeline.

    Attributes:
        video: the recording to analyse.
        capabilities: the participant's capability flags. Required, because the
            masking rule cannot be applied without them (build spec 2.6).
        scenario: mock mode only. Forces a named scenario - for instance
            ``qc_failed`` - so seed data and MSW fixtures can request a specific
            edge state instead of hoping the hash lands on one.
    """

    video: VideoRef
    capabilities: CapabilityProfile
    scenario: str | None = None


@dataclass(frozen=True, slots=True)
class Interval:
    """A closed time interval within a recording, in seconds."""

    start_s: float
    end_s: float

    def __post_init__(self) -> None:
        """Reject an interval that ends before it starts."""
        if self.end_s < self.start_s:
            raise ValueError(f"interval ends before it starts: {self.start_s} > {self.end_s}")

    @property
    def duration_s(self) -> float:
        """Length of the interval in seconds."""
        return self.end_s - self.start_s


@dataclass(frozen=True, slots=True)
class BehaviourEvent:
    """One detected behaviour, located in time.

    The intermediate representation between detection and feature assembly. The
    real pipeline produces a timeline of these; the feature extractors turn a
    timeline into the counts, durations, latencies and consistencies that feature
    schema v1 declares. Keeping the two apart means a feature definition can
    change without touching any detector.

    Attributes:
        kind: what was detected, for example ``gaze_to_parent`` or ``point``.
        interval: when it occurred.
        actor: ``child`` or ``parent``.
        confidence: detector confidence, 0-1.
        target: what the behaviour was directed at, when meaningful.
        part: which activity part the event falls in.
    """

    kind: str
    interval: Interval
    actor: str = "child"
    confidence: float = 1.0
    target: str | None = None
    part: ActivityPart | None = None


@dataclass(frozen=True, slots=True)
class DetectionTimeline:
    """Everything the detectors found in one recording.

    Attributes:
        events: every detected behaviour, ordered by start time.
        analysed_duration_s: length of recording actually analysed.
        sampled_frames: number of frames sampled.
        sampling_fps: the sampling rate used.
        child_track_coverage: proportion of sampled frames with the child tracked.
        parent_track_coverage: proportion of sampled frames with the parent tracked.
        audio_duration_s: length of usable audio.
    """

    events: tuple[BehaviourEvent, ...] = ()
    analysed_duration_s: float = 0.0
    sampled_frames: int = 0
    sampling_fps: float = 0.0
    child_track_coverage: float = 0.0
    parent_track_coverage: float = 0.0
    audio_duration_s: float = 0.0

    def of_kind(self, *kinds: str, actor: str = "child") -> tuple[BehaviourEvent, ...]:
        """Return the events of the given kinds, performed by ``actor``."""
        wanted = set(kinds)
        return tuple(e for e in self.events if e.kind in wanted and e.actor == actor)

    def first_after(self, kind: str, after_s: float, actor: str = "child") -> BehaviourEvent | None:
        """Return the first matching event starting at or after ``after_s``."""
        for event in self.events:
            if event.kind == kind and event.actor == actor and event.interval.start_s >= after_s:
                return event
        return None


@dataclass(frozen=True, slots=True)
class DomainEvidence:
    """How much scoreable evidence a domain has in one recording.

    Surfaced to the SLP alongside the profile: a domain rated from two scoreable
    features deserves less weight than one rated from twenty, and a domain whose
    evidence was masked away deserves the "Not physically demonstrable" notice
    rather than a low rating.
    """

    domain: Domain
    scoreable_features: int
    masked_features: int

    @property
    def is_fully_masked(self) -> bool:
        """Whether every feature contributing to this domain was masked."""
        return self.scoreable_features == 0 and self.masked_features > 0


@dataclass(frozen=True, slots=True)
class AnalysisDiagnostics:
    """Non-clinical detail about how an analysis ran.

    Stored for debugging and reprocessing decisions; never shown to a parent, and
    never allowed to contain PII.
    """

    mode: str
    extractor_version: str
    stages_run: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    timings_s: dict[str, float] = field(default_factory=dict)
