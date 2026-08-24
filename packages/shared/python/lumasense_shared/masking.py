"""Capability masking - the motor and sensory safeguard (build spec 2.6).

This module is the single implementation of the rule that makes the system safe
for children with multiple disabilities:

    A behaviour whose capability flag is not satisfied is MASKED: excluded from
    features and from profiling, **never scored zero**. The UI shows
    "Not physically demonstrable" and never implies absent communication.

A child with cerebral palsy may have clear communicative intent and joint
attention yet be unable to point. Scoring that child 0 on pointing would encode a
motor impairment as a communication impairment. Masking keeps the two apart.

``None`` means masked. ``0`` means the behaviour was scoreable and was observed
zero times. Nothing in the system may conflate them, and mock mode obeys the same
rule as real mode.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .generated.constants import (
    CAPABILITY_FLAGS,
    CAPABILITY_TAGS,
    DOMAIN_ORDER,
    FEATURES,
    CapabilityFlag,
    CapabilityTag,
    Domain,
)

#: A behavioural feature value: a number, or ``None`` meaning masked.
FeatureValue = float | int | bool | None


@dataclass(frozen=True, slots=True)
class CapabilityProfile:
    """The six capability flags for one participant (build spec 2.6).

    Attributes mirror ``packages/shared/spec/capability_flags.json`` exactly.
    ``upper_limb_restricted`` has inverted polarity: it masks when **true**.
    ``uses_aac`` is context only and never masks anything.
    """

    pointing_possible: bool = True
    reaching_possible: bool = True
    upper_limb_restricted: bool = False
    vision_adequate: bool = True
    hearing_adequate: bool = True
    uses_aac: bool = False

    @classmethod
    def permissive(cls) -> CapabilityProfile:
        """Return the profile in which nothing is masked.

        Used as the default before a clinical baseline exists, and by tests that
        are not exercising masking itself.
        """
        return cls()

    @classmethod
    def from_mapping(cls, values: Mapping[str, bool]) -> CapabilityProfile:
        """Build a profile from a flag-keyed mapping.

        Args:
            values: flag key to boolean. Missing flags take their spec default.

        Raises:
            KeyError: if the mapping contains a key that is not a capability flag.
        """
        unknown = set(values) - {flag.value for flag in CapabilityFlag}
        if unknown:
            raise KeyError(f"unknown capability flags: {sorted(unknown)}")
        defaults = {flag.value: info.default for flag, info in CAPABILITY_FLAGS.items()}
        merged = {**defaults, **dict(values)}
        return cls(
            pointing_possible=merged["pointing_possible"],
            reaching_possible=merged["reaching_possible"],
            upper_limb_restricted=merged["upper_limb_restricted"],
            vision_adequate=merged["vision_adequate"],
            hearing_adequate=merged["hearing_adequate"],
            uses_aac=merged["uses_aac"],
        )

    def as_mapping(self) -> Mapping[CapabilityFlag, bool]:
        """Return the profile keyed by :class:`CapabilityFlag`."""
        return {
            CapabilityFlag.POINTING_POSSIBLE: self.pointing_possible,
            CapabilityFlag.REACHING_POSSIBLE: self.reaching_possible,
            CapabilityFlag.UPPER_LIMB_RESTRICTED: self.upper_limb_restricted,
            CapabilityFlag.VISION_ADEQUATE: self.vision_adequate,
            CapabilityFlag.HEARING_ADEQUATE: self.hearing_adequate,
            CapabilityFlag.USES_AAC: self.uses_aac,
        }

    def unmet_conditions(self, tag: CapabilityTag) -> tuple[CapabilityFlag, ...]:
        """Return the flags that stop this profile from satisfying ``tag``.

        An empty tuple means the tag is satisfied.
        """
        values = self.as_mapping()
        return tuple(
            condition.flag
            for condition in CAPABILITY_TAGS[tag].conditions
            if values[condition.flag] is not condition.must_be
        )

    def satisfies(self, tag: CapabilityTag) -> bool:
        """Whether every condition of ``tag`` holds for this profile."""
        return not self.unmet_conditions(tag)


@dataclass(frozen=True, slots=True)
class MaskedFeatureSet:
    """A feature set after capability masking has been applied."""

    values: Mapping[str, FeatureValue]
    """Every feature key, with masked features set to ``None``."""

    masked_keys: tuple[str, ...]
    """Feature keys that were masked, in declaration order."""

    masked_reasons: Mapping[str, tuple[CapabilityFlag, ...]]
    """For each masked key, the capability flags responsible."""

    @property
    def scoreable_keys(self) -> tuple[str, ...]:
        """Feature keys that were not masked, in declaration order."""
        masked = set(self.masked_keys)
        return tuple(key for key in self.values if key not in masked)


def blocking_flags(feature_key: str, profile: CapabilityProfile) -> tuple[CapabilityFlag, ...]:
    """Return the capability flags that mask ``feature_key`` for this profile.

    Args:
        feature_key: a key declared in feature schema v1.
        profile: the participant's capability flags.

    Returns:
        The responsible flags, deduplicated and in canonical flag order. Empty if
        the feature is scoreable.

    Raises:
        KeyError: if ``feature_key`` is not declared in the feature schema.
    """
    feature = FEATURES[feature_key]
    blocking: list[CapabilityFlag] = []
    for tag in feature.requires:
        for flag in profile.unmet_conditions(tag):
            if flag not in blocking:
                blocking.append(flag)
    return tuple(sorted(blocking, key=lambda flag: CAPABILITY_FLAGS[flag].order))


def is_scoreable(feature_key: str, profile: CapabilityProfile) -> bool:
    """Whether ``feature_key`` can be scored for a child with this profile."""
    return not blocking_flags(feature_key, profile)


def apply_masking(
    values: Mapping[str, FeatureValue],
    profile: CapabilityProfile,
) -> MaskedFeatureSet:
    """Mask every feature the child cannot physically demonstrate.

    A masked feature is set to ``None``. It is never set to ``0``, never imputed,
    and never counted toward an average - see the module docstring.

    Args:
        values: raw feature values keyed by feature-schema key.
        profile: the participant's capability flags.

    Returns:
        The masked feature set, with the reason for every mask.

    Raises:
        KeyError: if ``values`` contains a key that feature schema v1 does not
            declare. The pipeline may not invent features.
    """
    unknown = set(values) - set(FEATURES)
    if unknown:
        raise KeyError(f"undeclared feature keys: {sorted(unknown)}")

    masked_values: dict[str, FeatureValue] = {}
    masked_keys: list[str] = []
    reasons: dict[str, tuple[CapabilityFlag, ...]] = {}

    for key, value in values.items():
        flags = blocking_flags(key, profile)
        if flags:
            masked_values[key] = None
            masked_keys.append(key)
            reasons[key] = flags
        else:
            masked_values[key] = value

    return MaskedFeatureSet(
        values=masked_values,
        masked_keys=tuple(masked_keys),
        masked_reasons=reasons,
    )


def scoreable_features_for_domain(
    domain: Domain,
    profile: CapabilityProfile,
) -> tuple[str, ...]:
    """Return the feature keys contributing to ``domain`` that this child can demonstrate."""
    return tuple(
        key
        for key, info in FEATURES.items()
        if domain in info.domains and is_scoreable(key, profile)
    )


def is_domain_scoreable(domain: Domain, profile: CapabilityProfile) -> bool:
    """Whether any feature contributing to ``domain`` survives masking.

    A domain with no scoreable features must be reported as
    "Not physically demonstrable" rather than rated. The feature schema is
    designed so that every domain retains at least one modality-independent
    feature under every capability profile; this function is the guard that keeps
    that true if the schema changes.
    """
    return bool(scoreable_features_for_domain(domain, profile))


def masked_domains(profile: CapabilityProfile) -> tuple[Domain, ...]:
    """Return the domains that cannot be rated at all for this child."""
    return tuple(domain for domain in DOMAIN_ORDER if not is_domain_scoreable(domain, profile))


def summarise_masking(profile: CapabilityProfile) -> Mapping[Domain, tuple[str, ...]]:
    """Return, per domain, the feature keys masked for this child.

    Drives the capability-masking notices shown on the Profile tab (build spec
    Section 6), so the SLP can see exactly what was excluded and why.
    """
    summary: dict[Domain, tuple[str, ...]] = {}
    for domain in DOMAIN_ORDER:
        summary[domain] = tuple(
            key
            for key, info in FEATURES.items()
            if domain in info.domains and not is_scoreable(key, profile)
        )
    return summary


def describe_masked_flags(flags: Iterable[CapabilityFlag]) -> str:
    """Render capability flags as a plain-language reason for masking.

    Uses each flag's ``masked_reason``, not its label. The labels are phrased
    positively - "Pointing is physically possible" - which would read as a
    contradiction when given as the reason a feature was excluded. The masked
    reason states the physical limitation, and never implies absent, unobserved
    or reduced communication (build spec 2.6).
    """
    reasons = [
        CAPABILITY_FLAGS[flag].masked_reason or CAPABILITY_FLAGS[flag].label for flag in flags
    ]
    if not reasons:
        return ""
    if len(reasons) == 1:
        return reasons[0]
    return ", ".join(reasons[:-1]) + " and " + reasons[-1]
