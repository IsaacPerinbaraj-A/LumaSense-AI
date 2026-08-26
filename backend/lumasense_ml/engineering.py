"""Turn a session's recordings and clinical baseline into one feature vector.

Three jobs, in order:

1. **Aggregate** the five activities' feature sets into one participant-level
   vector. Session metadata appears in every activity's output, so it is summed
   or averaged rather than repeated five times under colliding names.
2. **Encode** the nine clinical variables as numbers a linear model can read.
3. **Carry masking through.** A feature masked by the pipeline stays ``None``
   here and all the way into the model, which drops it. It is never imputed,
   never zero-filled, and never counted toward a mean.

Pure Python, no pandas: the vector is a dict, the models read dicts, and the whole
path is testable on the dev laptop.
"""

from __future__ import annotations

from lumasense_shared import (
    CLINICAL_VARIABLES,
    FEATURES,
    Activity,
    Domain,
    DomainRating,
    OverallLevel,
)
from lumasense_shared.masking import CapabilityProfile, is_scoreable
from lumasense_shared.schemas import BehaviouralFeatureSet, ClinicalBaseline, DomainRatingSet

from .contracts import FeatureVector

#: Session features are emitted per activity; aggregating them avoids five
#: colliding copies of the same name in the participant-level vector.
_SESSION_PREFIX = "session."

#: Names of the aggregated session summary features.
SESSION_SUMMARY_NAMES: tuple[str, ...] = (
    "session.total_duration_s",
    "session.mean_child_coverage",
    "session.mean_parent_coverage",
    "session.activities_present",
)

#: Clinical variables encoded as a normalised ordinal position, because their
#: value sets are ordered - "mild" through "profound", "independent" through
#: "dependent". Encoding them as an ordered scalar keeps that information, where
#: one-hot encoding would throw it away.
_ORDINAL_CLINICAL: tuple[str, ...] = (
    "developmental_level",
    "motor_status",
    "upper_limb_functional_status",
    "hearing_status",
    "vision_status",
    "aac_use_access",
)


def behavioural_feature_names() -> tuple[str, ...]:
    """Every activity-specific behavioural feature name, in schema order."""
    return tuple(key for key in FEATURES if not key.startswith(_SESSION_PREFIX))


def clinical_feature_names() -> tuple[str, ...]:
    """Every encoded clinical variable name, in baseline form order."""
    names: list[str] = ["clinical.age_months"]
    names.extend(f"clinical.{key}" for key in _ORDINAL_CLINICAL)
    # The participant group and the communication modes are unordered, so they
    # are one-hot encoded rather than given a spurious ranking.
    names.extend(f"clinical.group.{group}" for group in ("g1", "g2", "g3"))
    modes = CLINICAL_VARIABLES["current_communication_mode"].values
    names.extend(f"clinical.mode.{value.key}" for value in modes)
    names.append("clinical.uses_aac")
    return tuple(names)


def all_feature_names() -> tuple[str, ...]:
    """The full participant-level feature space, in a stable order."""
    return behavioural_feature_names() + SESSION_SUMMARY_NAMES + clinical_feature_names()


def build_feature_vector(
    feature_sets: tuple[BehaviouralFeatureSet, ...],
    baseline: ClinicalBaseline,
) -> FeatureVector:
    """Assemble one participant-level feature vector.

    Args:
        feature_sets: this session's behavioural features, one per analysed
            recording. Fewer than five is normal when an activity failed QC.
        baseline: the nine clinical variables and the six capability flags.

    Returns:
        The vector, with masked behavioural features left as ``None`` and the
        list of masked names recorded.
    """
    capabilities = baseline.capability_flags.to_profile()
    values: dict[str, float | None] = {}

    # --- behavioural features -------------------------------------------------
    # Start from the full declared space so a missing activity is explicitly
    # absent rather than silently omitted from the vector.
    for name in behavioural_feature_names():
        values[name] = None

    activities_seen: set[Activity] = set()
    for feature_set in feature_sets:
        activities_seen.add(feature_set.activity)
        for key, value in feature_set.values.items():
            if key.startswith(_SESSION_PREFIX):
                continue
            values[key] = None if value is None else float(value)

    # A feature the child cannot demonstrate stays masked even if some upstream
    # stage supplied a number for it. This is a belt-and-braces check: the
    # pipeline already masks, and this guarantees the model never sees a value it
    # should not, whatever produced the feature set.
    masked: list[str] = []
    for name in behavioural_feature_names():
        if not is_scoreable(name, capabilities):
            values[name] = None
            masked.append(name)
        elif values[name] is None:
            masked.append(name)

    values.update(_session_summary(feature_sets, len(activities_seen)))
    values.update(_encode_clinical(baseline))

    declared = behavioural_feature_names()
    present = sum(1 for name in declared if values[name] is not None)

    return FeatureVector(
        values=values,
        masked_names=tuple(masked),
        coverage=round(present / len(declared), 4) if declared else 0.0,
        activities_present=len(activities_seen),
    )


def _session_summary(
    feature_sets: tuple[BehaviouralFeatureSet, ...],
    activities_present: int,
) -> dict[str, float | None]:
    """Aggregate the per-activity session metadata into four summary features."""
    durations: list[float] = []
    child_coverage: list[float] = []
    parent_coverage: list[float] = []

    for feature_set in feature_sets:
        for key, value in feature_set.values.items():
            if value is None:
                continue
            if key == "session.duration_analysed_s":
                durations.append(float(value))
            elif key == "session.child_track_coverage":
                child_coverage.append(float(value))
            elif key == "session.parent_track_coverage":
                parent_coverage.append(float(value))

    return {
        "session.total_duration_s": round(sum(durations), 2) if durations else None,
        "session.mean_child_coverage": (
            round(sum(child_coverage) / len(child_coverage), 4) if child_coverage else None
        ),
        "session.mean_parent_coverage": (
            round(sum(parent_coverage) / len(parent_coverage), 4) if parent_coverage else None
        ),
        "session.activities_present": float(activities_present),
    }


def _encode_clinical(baseline: ClinicalBaseline) -> dict[str, float | None]:
    """Encode the nine clinical variables.

    Ordered variables become a normalised position on their own scale, so a model
    reads "more impaired" as a direction. Unordered ones - the diagnosis group and
    the communication modes - are one-hot encoded, because ranking them would
    invent an ordering the clinical framework does not assert.

    ``not_assessed`` is encoded as ``None`` rather than as a value, so an
    unassessed variable is dropped from the dot product exactly like a masked
    behavioural feature. Encoding it as a number would make "we did not measure
    this" indistinguishable from a measurement.
    """
    encoded: dict[str, float | None] = {
        "clinical.age_months": float(baseline.age_months),
    }

    for key in _ORDINAL_CLINICAL:
        info = CLINICAL_VARIABLES[key]
        selected = getattr(baseline, key)
        ordered = [v for v in info.values if not v.is_unknown]
        match = next((v for v in info.values if v.key == selected.value), None)
        if match is None or match.is_unknown or not ordered:
            encoded[f"clinical.{key}"] = None
            continue
        position = ordered.index(match) if match in ordered else 0
        denominator = max(1, len(ordered) - 1)
        encoded[f"clinical.{key}"] = round(position / denominator, 4)

    for group in ("g1", "g2", "g3"):
        encoded[f"clinical.group.{group}"] = 1.0 if baseline.diagnosis_group.value == group else 0.0

    selected_modes = {mode.value for mode in baseline.current_communication_mode}
    for value in CLINICAL_VARIABLES["current_communication_mode"].values:
        encoded[f"clinical.mode.{value.key}"] = 1.0 if value.key in selected_modes else 0.0

    encoded["clinical.uses_aac"] = 1.0 if baseline.capability_flags.uses_aac else 0.0
    return encoded


def domain_feature_names(domain: Domain) -> tuple[str, ...]:
    """The behavioural features that contribute to one domain, plus context.

    Each domain model reads its own contributing features rather than all 108.
    That keeps the models interpretable - a requesting model is built from
    requesting evidence - and it makes the masking correction meaningful, because
    the weight mass that goes missing is the weight mass for *that* domain.
    """
    behavioural = tuple(key for key, info in FEATURES.items() if domain in info.domains)
    return behavioural + SESSION_SUMMARY_NAMES + clinical_feature_names()


def overall_feature_names() -> tuple[str, ...]:
    """Features for the overall communication level.

    Reads the six domain ratings alongside the behavioural evidence. The overall
    level is explicitly not an average of those ratings (build spec 2.3), but it
    is certainly informed by them, and letting the model see the *pattern* is what
    allows it to distinguish a child who is uniformly emerging from one who is
    established in requesting and absent in declarative communication.
    """
    return (
        tuple(f"rating.{domain.value}" for domain in Domain)
        + behavioural_feature_names()
        + SESSION_SUMMARY_NAMES
        + clinical_feature_names()
    )


def with_domain_ratings(
    vector: FeatureVector,
    ratings: DomainRatingSet,
) -> FeatureVector:
    """Return a copy of ``vector`` with the six SLP domain ratings added.

    Used by LumaSense Predict, whose input includes the SLP's baseline ratings
    (build spec 2.7), and by the overall-level model.
    """
    values = dict(vector.values)
    for entry in ratings.ratings:
        values[f"rating.{entry.domain.value}"] = float(int(entry.rating))
    return FeatureVector(
        values=values,
        masked_names=vector.masked_names,
        coverage=vector.coverage,
        activities_present=vector.activities_present,
    )


def with_overall_level(vector: FeatureVector, level: OverallLevel) -> FeatureVector:
    """Return a copy of ``vector`` with the SLP's overall level added."""
    values = dict(vector.values)
    values["rating.overall_level"] = float(int(level))
    return FeatureVector(
        values=values,
        masked_names=vector.masked_names,
        coverage=vector.coverage,
        activities_present=vector.activities_present,
    )


def prediction_feature_names() -> tuple[str, ...]:
    """The full prognostic input (build spec 2.7).

    Baseline behavioural features, the six SLP domain ratings, the overall
    communication level, and the clinical variables.
    """
    return ("rating.overall_level", *overall_feature_names())


def rating_targets(ratings: DomainRatingSet) -> dict[Domain, DomainRating]:
    """Extract the six ratings as model targets."""
    return ratings.as_mapping()


def evidence_count(vector: FeatureVector, domain: Domain) -> int:
    """How many of a domain's contributing features carried a value.

    Surfaced to the SLP: a domain rated from three scoreable features deserves
    less weight than one rated from twenty, and the Profile tab shows that rather
    than presenting both with identical authority.
    """
    return sum(
        1
        for key, info in FEATURES.items()
        if domain in info.domains and vector.values.get(key) is not None
    )


def masked_domain_flags(
    domain: Domain,
    capabilities: CapabilityProfile,
) -> tuple[str, ...]:
    """The capability flags that mask every contributing feature of a domain.

    Empty unless the domain has no scoreable evidence at all - which the feature
    schema is designed to prevent, and which a test in ``packages/shared`` holds
    as an invariant.
    """
    contributing = [key for key, info in FEATURES.items() if domain in info.domains]
    if any(is_scoreable(key, capabilities) for key in contributing):
        return ()

    from lumasense_shared.masking import blocking_flags

    flags: list[str] = []
    for key in contributing:
        for flag in blocking_flags(key, capabilities):
            if flag.value not in flags:
                flags.append(flag.value)
    return tuple(flags)
