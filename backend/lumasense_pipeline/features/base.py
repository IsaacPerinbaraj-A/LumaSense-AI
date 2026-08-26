"""Shared helpers for turning a behaviour timeline into declared features.

Pure Python: no heavy import, so these are unit-testable on the dev laptop even
though the timelines they consume are produced on the GPU.

The vocabulary here mirrors the feature kinds in schema v1 - counts, rates,
durations, latencies, consistencies - so an extractor reads as a statement about
behaviour rather than as arithmetic over timestamps.
"""

from __future__ import annotations

from lumasense_shared import FEATURES, Activity

from ..contracts import BehaviourEvent, DetectionTimeline, Interval, PipelineError


class FeatureExtractionError(PipelineError):
    """An extractor produced a feature set that violates schema v1."""


def count(events: tuple[BehaviourEvent, ...]) -> float:
    """Number of discrete events."""
    return float(len(events))


def total_duration_s(events: tuple[BehaviourEvent, ...]) -> float:
    """Total time spent in a behaviour, merging overlaps.

    Overlaps are merged because two detectors firing on the same moment - a reach
    that is also object-directed, say - must not double-count the time.
    """
    if not events:
        return 0.0
    spans = sorted((e.interval.start_s, e.interval.end_s) for e in events)
    merged: list[list[float]] = [list(spans[0])]
    for start, end in spans[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return round(sum(end - start for start, end in merged), 3)


def mean_duration_s(events: tuple[BehaviourEvent, ...]) -> float:
    """Mean length of an individual event."""
    if not events:
        return 0.0
    return round(sum(e.interval.duration_s for e in events) / len(events), 3)


def rate_per_min(events: tuple[BehaviourEvent, ...], analysed_duration_s: float) -> float:
    """Events per minute of analysed recording."""
    if analysed_duration_s <= 0:
        return 0.0
    return round(len(events) * 60.0 / analysed_duration_s, 3)


def first_latency_s(
    events: tuple[BehaviourEvent, ...],
    since_s: float = 0.0,
) -> float:
    """Time from ``since_s`` to the first event.

    Returns ``0.0`` when nothing happened. A latency of zero is unambiguous here
    because the reconciliation and the feature semantics treat "no event" as a
    zero count, and the UI reads latency alongside its count.
    """
    candidates = [e for e in events if e.interval.start_s >= since_s]
    if not candidates:
        return 0.0
    return round(min(e.interval.start_s for e in candidates) - since_s, 3)


def mean_latency_s(
    events: tuple[BehaviourEvent, ...],
    prompts: tuple[float, ...],
    window_s: float = 10.0,
) -> float:
    """Mean latency from each prompt to the first response within ``window_s``.

    Prompts with no response inside the window are excluded rather than counted
    as the maximum. Including them would conflate "responded slowly" with "did not
    respond", which the protocol scores as different things - the response count
    already records the non-response.
    """
    latencies: list[float] = []
    for prompt_s in prompts:
        following = [
            e.interval.start_s - prompt_s
            for e in events
            if prompt_s <= e.interval.start_s <= prompt_s + window_s
        ]
        if following:
            latencies.append(min(following))
    if not latencies:
        return 0.0
    return round(sum(latencies) / len(latencies), 3)


def consistency(responded: int, opportunities: int) -> float:
    """Proportion of opportunities responded to, as a 0-1 consistency score."""
    if opportunities <= 0:
        return 0.0
    return round(min(1.0, responded / opportunities), 3)


def ratio(numerator: float, denominator: float) -> float:
    """Bounded ratio, safe when the denominator is zero."""
    if denominator <= 0:
        return 0.0
    return round(min(1.0, numerator / denominator), 3)


def reciprocity_index(
    child_turns: int,
    parent_turns: int,
) -> float:
    """How balanced an exchange was, on 0-1.

    1.0 is a perfectly even back-and-forth; 0.0 is entirely one-sided. Balance is
    the clinical construct - a child who takes every turn without leaving space is
    not being reciprocal any more than one who takes none.
    """
    total = child_turns + parent_turns
    if total <= 0:
        return 0.0
    balance = 1.0 - abs(child_turns - parent_turns) / total
    return round(max(0.0, min(1.0, balance)), 3)


def events_within(
    events: tuple[BehaviourEvent, ...],
    window: Interval,
) -> tuple[BehaviourEvent, ...]:
    """Events that start inside a time window."""
    return tuple(
        event for event in events if window.start_s <= event.interval.start_s <= window.end_s
    )


def session_features(timeline: DetectionTimeline) -> dict[str, float]:
    """The six activity-independent session metadata features."""
    return {
        "session.duration_analysed_s": round(timeline.analysed_duration_s, 2),
        "session.sampling_fps": round(timeline.sampling_fps, 2),
        "session.frames_sampled": float(timeline.sampled_frames),
        "session.child_track_coverage": round(timeline.child_track_coverage, 3),
        "session.parent_track_coverage": round(timeline.parent_track_coverage, 3),
        "session.audio_duration_s": round(timeline.audio_duration_s, 2),
    }


def expected_keys(activity: Activity) -> frozenset[str]:
    """Every feature key schema v1 declares for one activity, session keys included."""
    return frozenset(
        key for key, info in FEATURES.items() if info.activity in (activity.value, "any")
    )


def verify_complete(activity: Activity, values: dict[str, float | int | bool | None]) -> None:
    """Check an extractor produced exactly the activity's declared features.

    Raises:
        FeatureExtractionError: if a declared feature is missing or an undeclared
            one was produced. Both are bugs in the extractor, not data conditions,
            so they fail loudly rather than being silently tolerated.
    """
    expected = expected_keys(activity)
    produced = set(values)
    missing = sorted(expected - produced)
    extra = sorted(produced - expected)
    if missing or extra:
        raise FeatureExtractionError(
            f"{activity.value} extractor produced an invalid feature set; "
            f"missing={missing[:8]} unexpected={extra[:8]}"
        )
