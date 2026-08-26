"""Per-activity feature extractors (build spec 2.8).

One extractor per protocol activity, each producing exactly the feature set
schema v1 declares for it. Pure Python over a behaviour timeline, so every
extractor is unit-testable on the dev laptop without a GPU.

The timeline carries generic behaviour events - ``reach``, ``gaze_to_parent``,
``vocalization`` - plus protocol markers the orchestrator inserts for the
structured moments each activity contains: name calls in A1, the RJA probe in
A2B, the standardized prompt in A3, the demonstrations in A4B. Those markers are
what make latency and consistency measurable at all, because a latency is only
meaningful relative to the thing it responds to.
"""

from __future__ import annotations

from collections.abc import Callable

from lumasense_shared import Activity

from ..contracts import DetectionTimeline
from .base import (
    consistency,
    count,
    first_latency_s,
    mean_duration_s,
    mean_latency_s,
    rate_per_min,
    ratio,
    reciprocity_index,
    session_features,
    total_duration_s,
    verify_complete,
)

FeatureValues = dict[str, float | int | bool | None]

#: Marker event kinds the orchestrator inserts to locate protocol structure.
MARKER_NAME_CALL = "marker_name_call"
MARKER_RJA_PROBE = "marker_rja_probe"
MARKER_PROMPT = "marker_prompt"
MARKER_DEMONSTRATION = "marker_demonstration"
MARKER_PARENT_TURN = "marker_parent_turn"


def _marker_times(timeline: DetectionTimeline, kind: str) -> tuple[float, ...]:
    """Start times of a protocol marker, in order."""
    return tuple(
        event.interval.start_s
        for event in timeline.events
        if event.kind == kind and event.actor == "parent"
    )


def extract_a1(timeline: DetectionTimeline) -> FeatureValues:
    """A1 - Response to Name and Social Orientation.

    Everything here is measured relative to the name calls: a response is a
    behaviour that follows a call, and consistency is how many calls were
    responded to. Without the call markers none of these features has meaning.
    """
    calls = _marker_times(timeline, MARKER_NAME_CALL)
    call_count = float(len(calls))

    head_turns = timeline.of_kind("head_turn")
    vocal = timeline.of_kind("vocalization")
    behavioural = timeline.of_kind("body_orientation", "reach", "approach")
    gaze_parent = timeline.of_kind("gaze_to_parent")

    responded_calls = _calls_responded(calls, timeline)
    response_count = float(len(responded_calls))

    values: FeatureValues = {
        "a1.name_call.count": call_count,
        "a1.response.responded": response_count > 0,
        "a1.response.count": response_count,
        "a1.response.rate": ratio(response_count, call_count),
        "a1.response.latency_first_s": (
            round(responded_calls[0][1], 3) if responded_calls else 0.0
        ),
        "a1.response.latency_mean_s": (
            round(sum(latency for _, latency in responded_calls) / len(responded_calls), 3)
            if responded_calls
            else 0.0
        ),
        "a1.head_turn.count": count(head_turns),
        "a1.head_turn.latency_mean_s": mean_latency_s(head_turns, calls),
        "a1.head_orientation.toward_parent_ratio": ratio(
            total_duration_s(timeline.of_kind("head_toward_parent")),
            timeline.analysed_duration_s,
        ),
        "a1.gaze.toward_parent_count": count(gaze_parent),
        "a1.gaze.toward_parent_duration_s": total_duration_s(gaze_parent),
        "a1.gaze.toward_parent_latency_first_s": mean_latency_s(gaze_parent, calls),
        "a1.vocal.response_count": count(_following_any(vocal, calls)),
        "a1.vocal.response_latency_mean_s": mean_latency_s(vocal, calls),
        "a1.behavioural.response_count": count(_following_any(behavioural, calls)),
        "a1.consistency.across_trials": consistency(len(responded_calls), len(calls)),
    }
    values.update(session_features(timeline))
    verify_complete(Activity.A1, values)
    return values


def _calls_responded(
    calls: tuple[float, ...],
    timeline: DetectionTimeline,
    window_s: float = 8.0,
) -> list[tuple[float, float]]:
    """Return ``(call_time, latency)`` for each name call that got a response.

    A response is any of the modalities the protocol names - head turn, gaze,
    vocalization or behavioural orientation - so a child who cannot turn their
    head is not penalised for responding with gaze alone.
    """
    responses = timeline.of_kind(
        "head_turn", "gaze_to_parent", "vocalization", "body_orientation", "approach"
    )
    responded: list[tuple[float, float]] = []
    for call_s in calls:
        following = [
            event.interval.start_s - call_s
            for event in responses
            if call_s <= event.interval.start_s <= call_s + window_s
        ]
        if following:
            responded.append((call_s, min(following)))
    return responded


def _following_any(
    events: tuple,  # type: ignore[type-arg]
    prompts: tuple[float, ...],
    window_s: float = 8.0,
) -> tuple:  # type: ignore[type-arg]
    """Events that begin within ``window_s`` of any prompt."""
    return tuple(
        event
        for event in events
        if any(p <= event.interval.start_s <= p + window_s for p in prompts)
    )


def extract_a2(timeline: DetectionTimeline) -> FeatureValues:
    """A2 - Toy Presentation, Sharing and Joint Attention.

    Two parts with different logic. Part A is spontaneous: whatever the child did
    once the toy appeared. Part B is probed: each RJA probe is an opportunity, and
    what matters is how many were followed.
    """
    probes = _marker_times(timeline, MARKER_RJA_PROBE)
    probe_count = float(len(probes))

    gaze_toy = timeline.of_kind("gaze_to_object")
    gaze_parent = timeline.of_kind("gaze_to_parent")
    alternating = timeline.of_kind("gaze_alternating")
    reaches = timeline.of_kind("reach")
    points = timeline.of_kind("point")
    vocal = timeline.of_kind("vocalization")
    shows = timeline.of_kind("show")
    shares = timeline.of_kind("give")

    shifts = _following_any(timeline.of_kind("gaze_shift", "head_turn"), probes, window_s=6.0)
    attended = _following_any(timeline.of_kind("gaze_to_target"), probes, window_s=6.0)
    returned = timeline.of_kind("gaze_to_parent")
    returns_after_probe = _following_any(returned, probes, window_s=10.0)

    values: FeatureValues = {
        # --- Part A: toy presentation -----------------------------------------
        "a2a.gaze.to_toy_count": count(gaze_toy),
        "a2a.gaze.to_toy_duration_s": total_duration_s(gaze_toy),
        "a2a.gaze.to_toy_latency_s": first_latency_s(gaze_toy),
        "a2a.gaze.to_parent_count": count(gaze_parent),
        "a2a.gaze.to_parent_duration_s": total_duration_s(gaze_parent),
        "a2a.gaze.alternating_count": count(alternating),
        "a2a.gaze.alternating_rate_per_min": rate_per_min(
            alternating, timeline.analysed_duration_s
        ),
        "a2a.reach.count": count(reaches),
        "a2a.reach.latency_first_s": first_latency_s(reaches),
        "a2a.point.count": count(points),
        "a2a.point.latency_first_s": first_latency_s(points),
        "a2a.vocalization.count": count(vocal),
        "a2a.vocalization.total_duration_s": total_duration_s(vocal),
        "a2a.show.count": count(shows),
        "a2a.share.count": count(shares),
        # --- Part B: embedded RJA probe ---------------------------------------
        "a2b.probe.count": probe_count,
        "a2b.gaze_shift.count": count(shifts),
        "a2b.gaze_shift.latency_mean_s": mean_latency_s(shifts, probes, window_s=6.0),
        "a2b.head_orientation.toward_target_ratio": ratio(
            total_duration_s(timeline.of_kind("head_toward_target")),
            timeline.analysed_duration_s,
        ),
        "a2b.attention_to_target.success_count": count(attended),
        "a2b.attention_to_target.success_rate": ratio(len(attended), probe_count),
        "a2b.attention_to_target.duration_mean_s": mean_duration_s(attended),
        "a2b.return_to_parent.count": count(returns_after_probe),
        "a2b.return_to_parent.latency_mean_s": mean_latency_s(
            returns_after_probe, probes, window_s=10.0
        ),
    }
    values.update(session_features(timeline))
    verify_complete(Activity.A2, values)
    return values


def extract_a3(timeline: DetectionTimeline) -> FeatureValues:
    """A3 - Requesting a Desired Object.

    The central measure is the first communicative request in *any* modality.
    Taking the earliest across modalities is what keeps the activity fair to a
    child who cannot point or reach and requests vocally instead.
    """
    prompts = _marker_times(timeline, MARKER_PROMPT)

    gaze_object = timeline.of_kind("gaze_to_object")
    gaze_parent = timeline.of_kind("gaze_to_parent")
    alternating = timeline.of_kind("gaze_alternating")
    points = timeline.of_kind("point")
    reaches = timeline.of_kind("reach")
    gestures = timeline.of_kind("hand_gesture")
    vocal = timeline.of_kind("vocalization")
    approaches = timeline.of_kind("approach")

    requests = tuple(
        sorted(
            points + reaches + gestures + vocal + approaches,
            key=lambda event: event.interval.start_s,
        )
    )
    first_request_s = requests[0].interval.start_s if requests else 0.0

    values: FeatureValues = {
        "a3.gaze.to_object_count": count(gaze_object),
        "a3.gaze.to_object_duration_s": total_duration_s(gaze_object),
        "a3.gaze.to_parent_count": count(gaze_parent),
        "a3.gaze.alternating_count": count(alternating),
        "a3.point.count": count(points),
        "a3.point.latency_first_s": first_latency_s(points),
        "a3.reach.count": count(reaches),
        "a3.reach.latency_first_s": first_latency_s(reaches),
        "a3.hand_gesture.count": count(gestures),
        "a3.vocalization.count": count(vocal),
        "a3.vocalization.total_duration_s": total_duration_s(vocal),
        "a3.vocalization.latency_first_s": first_latency_s(vocal),
        "a3.movement_toward_object.count": count(approaches),
        "a3.request.latency_first_s": round(first_request_s, 3),
        "a3.request.repeated_attempts_count": float(max(0, len(requests) - 1)),
        "a3.persistence.duration_s": _persistence_s(requests),
        "a3.prompt.level_required": _prompt_level(requests, prompts),
        "a3.prompt.responded": bool(
            prompts and any(r.interval.start_s >= prompts[0] for r in requests)
        ),
    }
    values.update(session_features(timeline))
    verify_complete(Activity.A3, values)
    return values


def _persistence_s(requests: tuple) -> float:  # type: ignore[type-arg]
    """Span from the first request attempt to the last.

    Persistence is how long the child kept trying, which is the span of the
    attempts, not the sum of their durations - a child who reaches briefly three
    times over twenty seconds is persisting.
    """
    if len(requests) < 2:
        return 0.0
    return float(round(requests[-1].interval.end_s - requests[0].interval.start_s, 3))


def _prompt_level(requests: tuple, prompts: tuple[float, ...]) -> int:  # type: ignore[type-arg]
    """The lowest prompt level at which the child requested.

    0 is spontaneous, 1 follows the standardized minimal verbal prompt, 3 means no
    request was observed at any prompt level. Level 2 (a demonstrated model) is
    not used in A3, whose protocol allows only one standardized minimal prompt.
    """
    if not requests:
        return 3
    first_request_s = requests[0].interval.start_s
    if not prompts or first_request_s < prompts[0]:
        return 0
    return 1


def extract_a4(timeline: DetectionTimeline) -> FeatureValues:
    """A4 - Social Play, Turn-Taking and Imitation.

    Part A counts turns; Part B counts imitations against the demonstrations that
    were offered, so a child shown two actions is not penalised relative to one
    shown three.
    """
    parent_turns = _marker_times(timeline, MARKER_PARENT_TURN)
    demonstrations = _marker_times(timeline, MARKER_DEMONSTRATION)

    child_turns = timeline.of_kind("turn")
    initiations = timeline.of_kind("turn_initiation")
    responses = _following_any(child_turns, parent_turns, window_s=8.0)
    gaze_parent = timeline.of_kind("gaze_to_parent")
    engagement = timeline.of_kind("engaged")

    attempts = _following_any(timeline.of_kind("imitation_attempt"), demonstrations, window_s=10.0)
    successes = _following_any(timeline.of_kind("imitation_success"), demonstrations, window_s=10.0)
    motor = timeline.of_kind("imitation_motor")
    obj = timeline.of_kind("imitation_object")
    gesture = timeline.of_kind("imitation_gesture")
    similarity = [e.confidence for e in successes]

    values: FeatureValues = {
        # --- Part A: turn-taking ----------------------------------------------
        "a4a.turns.count": count(child_turns),
        "a4a.turns.child_initiated_count": count(initiations),
        "a4a.turns.child_responded_count": count(responses),
        "a4a.response.latency_mean_s": mean_latency_s(child_turns, parent_turns, window_s=8.0),
        "a4a.gaze.to_parent_count": count(gaze_parent),
        "a4a.gaze.to_parent_duration_s": total_duration_s(gaze_parent),
        "a4a.engagement.duration_s": total_duration_s(engagement),
        "a4a.reciprocity.index": reciprocity_index(len(child_turns), len(parent_turns)),
        # --- Part B: imitation probe ------------------------------------------
        "a4b.demonstration.count": float(len(demonstrations)),
        "a4b.imitation.any": len(successes) > 0,
        "a4b.imitation.attempt_count": count(attempts),
        "a4b.imitation.success_count": count(successes),
        "a4b.imitation.success_rate": ratio(len(successes), float(len(demonstrations))),
        "a4b.imitation.latency_mean_s": mean_latency_s(attempts, demonstrations, window_s=10.0),
        "a4b.imitation.movement_similarity_mean": (
            round(sum(similarity) / len(similarity), 3) if similarity else 0.0
        ),
        "a4b.imitation.motor_success_count": count(motor),
        "a4b.imitation.object_success_count": count(obj),
        "a4b.imitation.gesture_success_count": count(gesture),
        "a4b.prompt.level_required": 0 if successes else (2 if attempts else 3),
        "a4b.engagement.duration_s": total_duration_s(engagement),
    }
    values.update(session_features(timeline))
    verify_complete(Activity.A4, values)
    return values


def extract_a5(timeline: DetectionTimeline) -> FeatureValues:
    """A5 - Naturalistic Free Play.

    The only activity contributing to all six domains, and the one with no
    protocol markers: everything here is spontaneous, so every measure is a rate
    or a count over the whole recording rather than a response to a prompt.
    """
    vocal = timeline.of_kind("vocalization")
    speech_like = timeline.of_kind("speech_like")
    response_vocal = timeline.of_kind("response_vocalization")
    initiations = timeline.of_kind("initiation")
    attempts = timeline.of_kind("repeated_attempt")
    social_gaze = timeline.of_kind("gaze_to_parent")

    values: FeatureValues = {
        # --- requesting --------------------------------------------------------
        "a5.request.spontaneous_count": count(timeline.of_kind("request")),
        "a5.reach.count": count(timeline.of_kind("reach")),
        "a5.point.count": count(timeline.of_kind("point")),
        "a5.gaze.to_object_count": count(timeline.of_kind("gaze_to_object")),
        # --- declarative -------------------------------------------------------
        "a5.show.count": count(timeline.of_kind("show")),
        "a5.share.count": count(timeline.of_kind("give")),
        "a5.direct_attention.count": count(timeline.of_kind("direct_attention")),
        "a5.gaze.alternating_count": count(timeline.of_kind("gaze_alternating")),
        # --- joint attention ---------------------------------------------------
        "a5.rja.response_to_gaze_count": count(timeline.of_kind("rja_gaze_follow")),
        "a5.rja.response_to_point_count": count(timeline.of_kind("rja_point_follow")),
        "a5.attention_shift.count": count(timeline.of_kind("attention_shift")),
        # --- intentionality ----------------------------------------------------
        "a5.initiation.count": count(initiations),
        "a5.persistence.mean_duration_s": mean_duration_s(attempts),
        "a5.repeated_attempts.count": count(attempts),
        "a5.response.count": count(timeline.of_kind("response")),
        "a5.repair.count": count(timeline.of_kind("repair")),
        # --- imitation ---------------------------------------------------------
        "a5.imitation.spontaneous_count": count(timeline.of_kind("imitation_success")),
        "a5.imitation.object_count": count(timeline.of_kind("imitation_object")),
        "a5.imitation.gesture_count": count(timeline.of_kind("imitation_gesture")),
        # --- social engagement -------------------------------------------------
        "a5.turn_taking.turns_count": count(timeline.of_kind("turn")),
        "a5.shared_engagement.duration_s": total_duration_s(timeline.of_kind("engaged")),
        "a5.social_gaze.count": count(social_gaze),
        "a5.social_gaze.duration_s": total_duration_s(social_gaze),
        "a5.reciprocity.index": reciprocity_index(
            len(timeline.of_kind("turn")),
            len(timeline.of_kind("turn", actor="parent")),
        ),
        # --- vocal behaviour ---------------------------------------------------
        "a5.vocalization.count": count(vocal),
        "a5.vocalization.total_duration_s": total_duration_s(vocal),
        "a5.vocalization.mean_duration_s": mean_duration_s(vocal),
        "a5.response_vocalization.count": count(response_vocal),
        "a5.speech_like.count": count(speech_like),
        "a5.speech_like.ratio": ratio(len(speech_like), float(len(vocal))),
    }
    values.update(session_features(timeline))
    verify_complete(Activity.A5, values)
    return values


#: Activity to extractor. The orchestrator dispatches through this rather than
#: branching, so adding an activity means adding one entry.
EXTRACTORS: dict[Activity, Callable[[DetectionTimeline], FeatureValues]] = {
    Activity.A1: extract_a1,
    Activity.A2: extract_a2,
    Activity.A3: extract_a3,
    Activity.A4: extract_a4,
    Activity.A5: extract_a5,
}


def extract(activity: Activity, timeline: DetectionTimeline) -> FeatureValues:
    """Run the extractor for one activity.

    Args:
        activity: which activity the recording is.
        timeline: the detected behaviour timeline.

    Returns:
        Exactly the feature set schema v1 declares for that activity, before
        capability masking.

    Raises:
        FeatureExtractionError: if the extractor's output does not match the schema.
    """
    return EXTRACTORS[activity](timeline)
