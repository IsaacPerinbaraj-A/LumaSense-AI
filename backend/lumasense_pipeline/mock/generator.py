"""Generate deterministic, clinically coherent mock feature values.

The naive approach - draw each of the 114 features independently from its
declared range - produces data that is internally contradictory: a child with
zero responses but a 0.9 response rate, a 30-second persistence with no repeated
attempts. That data would look fine in a UI and would teach the P7 demo models
nonsense.

So values are **derived from a latent ability**, not drawn independently:

1. Each feature's ability is the mean latent ability of the domains it feeds.
2. The ability maps onto the feature's declared range, with the sense that the
   feature's kind implies - a higher ability means *more* reaches but *shorter*
   latencies and *lower* prompt levels.
3. Recording quality attenuates everything, because a badly framed recording
   catches less of what the child actually did.
4. A reconciliation pass then repairs the arithmetic relationships the schema
   implies - rates against their counts, successes against their opportunities,
   booleans against the counts they summarise.

Capability masking is applied last, through the same shared code path the real
provider uses, so mock mode obeys build spec 2.6 exactly as real mode does.
"""

from __future__ import annotations

from lumasense_shared import FEATURES, Activity, Domain, FeatureKind
from lumasense_shared.masking import CapabilityProfile, FeatureValue

from .rng import ChildProfile, DeterministicRng, RecordingQuality, clamp, seed_from
from .scenarios import Scenario

#: Feature kinds where a *higher* latent ability implies a *lower* value.
#: A child who communicates well responds sooner and needs less prompting.
_INVERTED_KINDS: frozenset[FeatureKind] = frozenset({FeatureKind.LATENCY_S, FeatureKind.ORDINAL})

#: Threshold on latent ability above which a boolean feature reads true.
_BOOLEAN_THRESHOLD = 0.35


def generate_raw_features(
    activity: Activity,
    child: ChildProfile,
    quality: RecordingQuality,
    scenario: Scenario,
    video_id: str,
    analysed_duration_s: float,
) -> dict[str, FeatureValue]:
    """Generate every feature for one activity, before capability masking.

    Args:
        activity: which activity this recording is.
        child: the participant's latent ability, stable across their recordings.
        quality: how well this particular recording was made.
        scenario: forced scenario, which may scale ability or quality.
        video_id: seeds the per-recording noise.
        analysed_duration_s: length of recording analysed, for session features.

    Returns:
        Raw feature values keyed by feature-schema key. Masking is applied by the
        caller, so this function never has to know about capability flags.
    """
    rng = DeterministicRng(seed_from("features", video_id, activity.value))
    quality_factor = clamp(quality.overall * scenario.quality_scale, 0.15, 1.0)

    values: dict[str, FeatureValue] = {}
    for key, info in FEATURES.items():
        if info.activity not in (activity.value, "any"):
            continue
        values[key] = _generate_one(
            key=key,
            rng=rng,
            child=child,
            scenario=scenario,
            quality_factor=quality_factor,
            analysed_duration_s=analysed_duration_s,
        )

    _reconcile(values, activity, analysed_duration_s, quality)
    return values


def _generate_one(
    *,
    key: str,
    rng: DeterministicRng,
    child: ChildProfile,
    scenario: Scenario,
    quality_factor: float,
    analysed_duration_s: float,
) -> FeatureValue:
    """Map one feature's latent ability onto its declared range."""
    info = FEATURES[key]

    if key.startswith("session."):
        return _session_value(key, analysed_duration_s, quality_factor)

    ability = clamp(child.ability_for(info.domains) * scenario.ability_scale, 0.0, 1.0)
    # Per-recording noise: the same child does not behave identically every time.
    ability = clamp(ability + rng.normal(0.0, 0.09), 0.0, 1.0)

    # A poorly made recording surfaces less of the behaviour that occurred. It
    # does not make the child less able, so quality attenuates the observation
    # rather than the underlying ability.
    observed = ability * (0.55 + 0.45 * quality_factor)

    position = 1.0 - observed if info.kind in _INVERTED_KINDS else observed
    low, high = info.mock_min, info.mock_max
    raw = low + position * (high - low)

    if info.kind is FeatureKind.BOOLEAN:
        return observed > _BOOLEAN_THRESHOLD
    if info.kind is FeatureKind.ORDINAL:
        return int(round(clamp(raw, low, high)))
    if info.kind in (FeatureKind.COUNT, FeatureKind.RATE_PER_MIN):
        return float(max(0, round(rng.jitter(raw, 0.18))))
    if info.kind in (FeatureKind.DURATION_S, FeatureKind.LATENCY_S):
        return round(clamp(rng.jitter(raw, 0.15), low, high), 2)
    # ratio, consistency, similarity, index - all bounded 0-1 scores.
    return round(clamp(rng.jitter(raw, 0.10), low, high), 3)


def _session_value(key: str, analysed_duration_s: float, quality_factor: float) -> FeatureValue:
    """Session-level metadata, derived from the recording rather than the child."""
    sampling_fps = 12.0
    if key == "session.duration_analysed_s":
        return round(analysed_duration_s, 2)
    if key == "session.sampling_fps":
        return sampling_fps
    if key == "session.frames_sampled":
        return float(int(analysed_duration_s * sampling_fps))
    if key == "session.child_track_coverage":
        return round(clamp(0.55 + 0.44 * quality_factor), 3)
    if key == "session.parent_track_coverage":
        return round(clamp(0.40 + 0.55 * quality_factor), 3)
    if key == "session.audio_duration_s":
        return round(analysed_duration_s * clamp(0.85 + 0.15 * quality_factor), 2)
    return 0.0  # pragma: no cover - every session key is handled above


def _reconcile(
    values: dict[str, FeatureValue],
    activity: Activity,
    analysed_duration_s: float,
    quality: RecordingQuality,
) -> None:
    """Repair the arithmetic relationships the feature schema implies.

    Mutates ``values`` in place. Every rule here encodes something a clinician
    would notice immediately if it were violated - a response rate that does not
    match the responses counted, more successful imitations than demonstrations
    offered, a child recorded as persisting with no attempts to persist at.
    """
    if activity is Activity.A1:
        _reconcile_a1(values)
    elif activity is Activity.A2:
        _reconcile_a2(values)
    elif activity is Activity.A3:
        _reconcile_a3(values)
    elif activity is Activity.A4:
        _reconcile_a4(values)
    elif activity is Activity.A5:
        _reconcile_a5(values, analysed_duration_s)

    _cap_durations(values, analysed_duration_s)
    _cap_latencies(values, analysed_duration_s)
    del quality  # quality shaped generation; reconciliation is arithmetic only


def _num(values: dict[str, FeatureValue], key: str) -> float:
    """Read a feature as a float, treating absent or null as zero."""
    value = values.get(key)
    if value is None or isinstance(value, bool):
        return 0.0
    return float(value)


def _reconcile_a1(values: dict[str, FeatureValue]) -> None:
    """A1: responses cannot exceed name calls, and the rate must match them."""
    calls = max(1.0, _num(values, "a1.name_call.count"))
    values["a1.name_call.count"] = calls

    responses = min(_num(values, "a1.response.count"), calls)
    values["a1.response.count"] = responses
    values["a1.response.rate"] = round(responses / calls, 3)
    values["a1.response.responded"] = responses > 0

    # A head turn, a vocalization and a behavioural response are each one way of
    # responding, so none of them can outnumber the responses themselves.
    for key in (
        "a1.head_turn.count",
        "a1.vocal.response_count",
        "a1.behavioural.response_count",
    ):
        values[key] = min(_num(values, key), responses)

    # Consistency is meaningless with no responses, and perfect with all of them.
    if responses == 0:
        values["a1.consistency.across_trials"] = 0.0
        for key in (
            "a1.response.latency_first_s",
            "a1.response.latency_mean_s",
            "a1.head_turn.latency_mean_s",
            "a1.vocal.response_latency_mean_s",
            "a1.gaze.toward_parent_latency_first_s",
        ):
            values[key] = 0.0
    elif responses == calls:
        values["a1.consistency.across_trials"] = round(
            max(_num(values, "a1.consistency.across_trials"), 0.75), 3
        )

    if _num(values, "a1.gaze.toward_parent_count") == 0:
        values["a1.gaze.toward_parent_duration_s"] = 0.0
        values["a1.gaze.toward_parent_latency_first_s"] = 0.0


def _reconcile_a2(values: dict[str, FeatureValue]) -> None:
    """A2: alternating gaze needs both targets; RJA successes need probes."""
    to_toy = _num(values, "a2a.gaze.to_toy_count")
    to_parent = _num(values, "a2a.gaze.to_parent_count")
    # Alternating gaze is a shift between toy and parent, so it is bounded by the
    # rarer of the two.
    values["a2a.gaze.alternating_count"] = min(
        _num(values, "a2a.gaze.alternating_count"), min(to_toy, to_parent)
    )
    if to_toy == 0:
        values["a2a.gaze.to_toy_duration_s"] = 0.0
        values["a2a.gaze.to_toy_latency_s"] = 0.0
    if to_parent == 0:
        values["a2a.gaze.to_parent_duration_s"] = 0.0

    # Sharing an object requires holding it up first.
    values["a2a.share.count"] = min(_num(values, "a2a.share.count"), _num(values, "a2a.show.count"))

    probes = max(1.0, _num(values, "a2b.probe.count"))
    values["a2b.probe.count"] = probes
    successes = min(_num(values, "a2b.attention_to_target.success_count"), probes)
    values["a2b.attention_to_target.success_count"] = successes
    values["a2b.attention_to_target.success_rate"] = round(successes / probes, 3)
    values["a2b.gaze_shift.count"] = min(_num(values, "a2b.gaze_shift.count"), probes)
    values["a2b.return_to_parent.count"] = min(
        _num(values, "a2b.return_to_parent.count"), successes
    )

    if successes == 0:
        values["a2b.attention_to_target.duration_mean_s"] = 0.0
        values["a2b.gaze_shift.latency_mean_s"] = 0.0
        values["a2b.return_to_parent.count"] = 0.0
        values["a2b.return_to_parent.latency_mean_s"] = 0.0


def _reconcile_a3(values: dict[str, FeatureValue]) -> None:
    """A3: a request in any modality drives latency, persistence and prompt level."""
    modalities = (
        _num(values, "a3.point.count")
        + _num(values, "a3.reach.count")
        + _num(values, "a3.vocalization.count")
        + _num(values, "a3.hand_gesture.count")
        + _num(values, "a3.movement_toward_object.count")
    )

    if modalities == 0:
        # No request was made at all: nothing downstream can be non-zero.
        for key in (
            "a3.request.latency_first_s",
            "a3.request.repeated_attempts_count",
            "a3.persistence.duration_s",
        ):
            values[key] = 0.0
        values["a3.prompt.responded"] = False
        values["a3.prompt.level_required"] = 3
    else:
        # Repeated attempts are additional to the first, so they cannot exceed
        # the total minus one.
        values["a3.request.repeated_attempts_count"] = min(
            _num(values, "a3.request.repeated_attempts_count"), max(0.0, modalities - 1)
        )
        if _num(values, "a3.request.latency_first_s") == 0:
            values["a3.request.latency_first_s"] = 1.5

    # A child who requested spontaneously did not need a prompt.
    if _num(values, "a3.prompt.level_required") == 0:
        values["a3.prompt.responded"] = True

    for count_key, dependent_keys in (
        ("a3.point.count", ("a3.point.latency_first_s",)),
        ("a3.reach.count", ("a3.reach.latency_first_s",)),
        (
            "a3.vocalization.count",
            ("a3.vocalization.total_duration_s", "a3.vocalization.latency_first_s"),
        ),
        ("a3.gaze.to_object_count", ("a3.gaze.to_object_duration_s",)),
    ):
        if _num(values, count_key) == 0:
            for dependent in dependent_keys:
                values[dependent] = 0.0

    # Alternating gaze needs looks at both the object and the parent.
    values["a3.gaze.alternating_count"] = min(
        _num(values, "a3.gaze.alternating_count"),
        min(_num(values, "a3.gaze.to_object_count"), _num(values, "a3.gaze.to_parent_count")),
    )


def _reconcile_a4(values: dict[str, FeatureValue]) -> None:
    """A4: turns split into initiations and responses; imitations need demonstrations."""
    turns = _num(values, "a4a.turns.count")
    initiated = _num(values, "a4a.turns.child_initiated_count")
    responded = _num(values, "a4a.turns.child_responded_count")
    if initiated + responded > turns:
        # Scale both down proportionally rather than truncating one arbitrarily.
        total = initiated + responded
        scale = turns / total if total > 0 else 0.0
        initiated = float(int(initiated * scale))
        responded = max(0.0, turns - initiated)
        values["a4a.turns.child_initiated_count"] = initiated
        values["a4a.turns.child_responded_count"] = responded

    if turns == 0:
        for key in (
            "a4a.response.latency_mean_s",
            "a4a.engagement.duration_s",
            "a4a.reciprocity.index",
            "a4a.turns.child_initiated_count",
            "a4a.turns.child_responded_count",
        ):
            values[key] = 0.0
    if _num(values, "a4a.gaze.to_parent_count") == 0:
        values["a4a.gaze.to_parent_duration_s"] = 0.0

    demonstrations = max(1.0, _num(values, "a4b.demonstration.count"))
    values["a4b.demonstration.count"] = demonstrations
    attempts = min(_num(values, "a4b.imitation.attempt_count"), demonstrations)
    successes = min(_num(values, "a4b.imitation.success_count"), attempts)
    values["a4b.imitation.attempt_count"] = attempts
    values["a4b.imitation.success_count"] = successes
    values["a4b.imitation.success_rate"] = round(successes / demonstrations, 3)
    values["a4b.imitation.any"] = successes > 0

    # The three imitation types partition the successes exactly: every successful
    # imitation was of some type, so the typed counts must sum to the total, not
    # merely stay under it.
    typed = (
        "a4b.imitation.motor_success_count",
        "a4b.imitation.object_success_count",
        "a4b.imitation.gesture_success_count",
    )
    remaining = successes
    for key in typed:
        allocated = min(_num(values, key), remaining)
        values[key] = allocated
        remaining -= allocated
    if remaining > 0:
        # Attribute the unallocated successes to motor imitation, the type the
        # protocol demonstrates first and the one least dependent on an object.
        values[typed[0]] = _num(values, typed[0]) + remaining

    if attempts == 0:
        values["a4b.imitation.latency_mean_s"] = 0.0
        values["a4b.imitation.movement_similarity_mean"] = 0.0
        values["a4b.prompt.level_required"] = 3


def _reconcile_a5(values: dict[str, FeatureValue], analysed_duration_s: float) -> None:
    """A5: free play - vocal arithmetic, and initiations bounding what follows."""
    vocalizations = _num(values, "a5.vocalization.count")
    if vocalizations == 0:
        for key in (
            "a5.vocalization.total_duration_s",
            "a5.vocalization.mean_duration_s",
            "a5.response_vocalization.count",
            "a5.speech_like.count",
            "a5.speech_like.ratio",
        ):
            values[key] = 0.0
    else:
        total = _num(values, "a5.vocalization.total_duration_s")
        values["a5.vocalization.mean_duration_s"] = round(total / vocalizations, 3)
        speech_like = min(_num(values, "a5.speech_like.count"), vocalizations)
        values["a5.speech_like.count"] = speech_like
        values["a5.speech_like.ratio"] = round(speech_like / vocalizations, 3)
        values["a5.response_vocalization.count"] = min(
            _num(values, "a5.response_vocalization.count"), vocalizations
        )

    # Communication repair only happens after an attempt that failed.
    attempts = _num(values, "a5.initiation.count") + _num(values, "a5.repeated_attempts.count")
    values["a5.repair.count"] = min(_num(values, "a5.repair.count"), attempts)
    if attempts == 0:
        values["a5.persistence.mean_duration_s"] = 0.0

    # Spontaneous requests are expressed through some modality.
    request_modalities = (
        _num(values, "a5.reach.count") + _num(values, "a5.point.count") + vocalizations
    )
    values["a5.request.spontaneous_count"] = min(
        _num(values, "a5.request.spontaneous_count"), max(request_modalities, 0.0)
    )

    # Sharing follows showing; alternating gaze needs object-directed looks.
    values["a5.share.count"] = min(_num(values, "a5.share.count"), _num(values, "a5.show.count"))
    values["a5.gaze.alternating_count"] = min(
        _num(values, "a5.gaze.alternating_count"), _num(values, "a5.gaze.to_object_count")
    )
    if _num(values, "a5.social_gaze.count") == 0:
        values["a5.social_gaze.duration_s"] = 0.0

    # Shared engagement cannot exceed the recording.
    values["a5.shared_engagement.duration_s"] = round(
        min(_num(values, "a5.shared_engagement.duration_s"), analysed_duration_s * 0.9), 2
    )


def _cap_durations(values: dict[str, FeatureValue], analysed_duration_s: float) -> None:
    """No accumulated duration may exceed the recording it was measured in."""
    for key, value in list(values.items()):
        if key.startswith("session.") or value is None or isinstance(value, bool):
            continue
        if FEATURES[key].kind is FeatureKind.DURATION_S and float(value) > analysed_duration_s:
            values[key] = round(analysed_duration_s * 0.9, 2)


def _cap_latencies(values: dict[str, FeatureValue], analysed_duration_s: float) -> None:
    """No latency may exceed the recording, since the event happened within it."""
    for key, value in list(values.items()):
        if key.startswith("session.") or value is None or isinstance(value, bool):
            continue
        if FEATURES[key].kind is FeatureKind.LATENCY_S and float(value) > analysed_duration_s:
            values[key] = round(analysed_duration_s * 0.8, 2)


def domain_ability_summary(child: ChildProfile) -> dict[Domain, float]:
    """Expose the latent abilities behind a mock child.

    Used by the P2 seed script and the P7 synthetic-data generator so demo SLP
    ratings agree with the mock behavioural features rather than contradicting
    them - a demo dataset where the AI profile and the SLP ratings disagree at
    random would make the whole workspace look broken.
    """
    return dict(child.abilities)


def profile_for_capabilities(
    child: ChildProfile,
    capabilities: CapabilityProfile,
) -> ChildProfile:
    """Return the child unchanged.

    Capability flags must never alter a child's latent communicative ability -
    that is precisely the confusion build spec 2.6 exists to prevent. They affect
    only which features are *observable*, which is handled by masking. This
    function exists so the intent is explicit at the call site rather than
    implied by an absence.
    """
    del capabilities
    return child
