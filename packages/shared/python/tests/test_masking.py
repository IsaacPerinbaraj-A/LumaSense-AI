"""Tests for the capability-masking safeguard (build spec 2.6).

Laptop-safe: pure logic, no database, no GPU, no network.

The rule under test is the one that makes the system safe for children with
multiple disabilities: a behaviour that cannot be physically demonstrated is
excluded, not scored zero. A test here failing means the system is at risk of
recording a motor or sensory impairment as a communication impairment.
"""

from __future__ import annotations

import pytest

from lumasense_shared import (
    DOMAIN_ORDER,
    FEATURES,
    MASKABLE_FEATURE_KEYS,
    CapabilityFlag,
    CapabilityProfile,
    Domain,
    apply_masking,
    blocking_flags,
    is_domain_scoreable,
    is_scoreable,
    masked_domains,
    scoreable_features_for_domain,
    summarise_masking,
)
from lumasense_shared.masking import describe_masked_flags

#: A child with cerebral palsy who cannot point or reach, and whose upper-limb
#: movement is restricted - but whose vision, hearing and communicative intent
#: are intact. This is the case the safeguard exists for.
CP_PROFILE = CapabilityProfile(
    pointing_possible=False,
    reaching_possible=False,
    upper_limb_restricted=True,
)

#: A child with a visual impairment who communicates without conventional gaze.
VISION_PROFILE = CapabilityProfile(vision_adequate=False)

#: A child who cannot hear their name being called.
HEARING_PROFILE = CapabilityProfile(hearing_adequate=False)

#: The most restrictive profile the flags allow.
MOST_RESTRICTED = CapabilityProfile(
    pointing_possible=False,
    reaching_possible=False,
    upper_limb_restricted=True,
    vision_adequate=False,
    hearing_adequate=False,
)


@pytest.mark.laptop_safe
def test_permissive_profile_masks_nothing() -> None:
    """With every capability intact, no feature is masked."""
    profile = CapabilityProfile.permissive()
    assert not masked_domains(profile)
    assert all(is_scoreable(key, profile) for key in FEATURES)


@pytest.mark.laptop_safe
def test_pointing_features_are_masked_not_zeroed_for_a_child_who_cannot_point() -> None:
    """The core rule: a masked feature is null, never 0 (build spec 2.6)."""
    raw = {"a3.point.count": 0.0, "a3.vocalization.count": 4.0}
    masked = apply_masking(raw, CP_PROFILE)

    assert masked.values["a3.point.count"] is None, "pointing must be masked, not scored zero"
    assert masked.values["a3.vocalization.count"] == 4.0, "vocalization is still scoreable"
    assert masked.masked_keys == ("a3.point.count",)
    assert CapabilityFlag.POINTING_POSSIBLE in masked.masked_reasons["a3.point.count"]


@pytest.mark.laptop_safe
def test_upper_limb_restriction_has_inverted_polarity() -> None:
    """``upper_limb_restricted`` masks when TRUE, unlike the ability flags."""
    unrestricted = CapabilityProfile(upper_limb_restricted=False)
    restricted = CapabilityProfile(upper_limb_restricted=True)

    assert is_scoreable("a3.hand_gesture.count", unrestricted)
    assert not is_scoreable("a3.hand_gesture.count", restricted)
    assert blocking_flags("a3.hand_gesture.count", restricted) == (
        CapabilityFlag.UPPER_LIMB_RESTRICTED,
    )


@pytest.mark.laptop_safe
def test_uses_aac_is_context_and_never_masks() -> None:
    """``uses_aac`` informs interpretation but must not exclude any feature."""
    without = CapabilityProfile(uses_aac=False)
    with_aac = CapabilityProfile(uses_aac=True)

    for key in FEATURES:
        assert blocking_flags(key, without) == blocking_flags(key, with_aac)


@pytest.mark.laptop_safe
def test_gaze_features_are_masked_for_a_child_with_visual_impairment() -> None:
    """A child may show communicative intent without conventional gaze behaviours."""
    assert not is_scoreable("a2b.gaze_shift.count", VISION_PROFILE)
    assert is_scoreable("a2b.head_orientation.toward_target_ratio", VISION_PROFILE)


@pytest.mark.laptop_safe
def test_response_to_name_is_masked_for_a_child_who_cannot_hear() -> None:
    """A child who cannot hear their name cannot be scored on responding to it."""
    assert not is_scoreable("a1.response.count", HEARING_PROFILE)
    assert not is_scoreable("a1.consistency.across_trials", HEARING_PROFILE)
    assert blocking_flags("a1.response.count", HEARING_PROFILE) == (
        CapabilityFlag.HEARING_ADEQUATE,
    )


@pytest.mark.laptop_safe
@pytest.mark.parametrize("domain", list(DOMAIN_ORDER))
def test_no_domain_becomes_unrateable_under_any_capability_profile(domain: Domain) -> None:
    """Every domain keeps at least one modality-independent feature.

    This is the clinical property that makes the six-domain profile usable for
    children with multiple disabilities: no combination of motor or sensory
    limitations may leave a domain with nothing to score. If this fails, the
    feature schema has lost its modality-independent evidence for that domain and
    a child would be reported as unrateable rather than as communicating.
    """
    assert is_domain_scoreable(
        domain, MOST_RESTRICTED
    ), f"{domain.value} has no scoreable features under the most restrictive profile"


@pytest.mark.laptop_safe
def test_most_restricted_profile_still_masks_a_substantial_share_of_features() -> None:
    """The safeguard is doing real work, not quietly passing everything through."""
    masked = [key for key in FEATURES if not is_scoreable(key, MOST_RESTRICTED)]
    assert len(masked) == len(MASKABLE_FEATURE_KEYS)
    assert len(masked) > len(FEATURES) // 3


@pytest.mark.laptop_safe
def test_apply_masking_rejects_undeclared_features() -> None:
    """The pipeline may not invent a feature that schema v1 does not declare."""
    with pytest.raises(KeyError, match="undeclared feature keys"):
        apply_masking({"a3.telepathy.count": 1.0}, CapabilityProfile.permissive())


@pytest.mark.laptop_safe
def test_blocking_flags_rejects_undeclared_features() -> None:
    """An unknown feature key is an error, not a silent pass."""
    with pytest.raises(KeyError):
        blocking_flags("not.a.feature", CapabilityProfile.permissive())


@pytest.mark.laptop_safe
def test_scoreable_features_for_domain_shrinks_with_capability_loss() -> None:
    """Losing a capability reduces, never increases, the evidence for a domain."""
    for domain in DOMAIN_ORDER:
        full = set(scoreable_features_for_domain(domain, CapabilityProfile.permissive()))
        reduced = set(scoreable_features_for_domain(domain, MOST_RESTRICTED))
        assert reduced <= full


@pytest.mark.laptop_safe
def test_summarise_masking_reports_every_masked_feature_per_domain() -> None:
    """The Profile tab can tell the SLP exactly what was excluded, and for which domain."""
    summary = summarise_masking(CP_PROFILE)
    assert set(summary) == set(DOMAIN_ORDER)
    assert "a3.point.count" in summary[Domain.REQUESTING]
    assert "a3.vocalization.count" not in summary[Domain.REQUESTING]


@pytest.mark.laptop_safe
def test_from_mapping_rejects_unknown_flags() -> None:
    """A capability profile cannot be built from an unrecognised flag."""
    with pytest.raises(KeyError, match="unknown capability flags"):
        CapabilityProfile.from_mapping({"can_fly": True})


@pytest.mark.laptop_safe
def test_from_mapping_falls_back_to_spec_defaults() -> None:
    """Unspecified flags take their specification default rather than masking."""
    profile = CapabilityProfile.from_mapping({"vision_adequate": False})
    assert profile.vision_adequate is False
    assert profile.pointing_possible is True
    assert profile.uses_aac is False


@pytest.mark.laptop_safe
def test_describe_masked_flags_never_implies_absent_communication() -> None:
    """Masking explanations are phrased as physical limits, not as missing behaviour."""
    text = describe_masked_flags(
        (CapabilityFlag.POINTING_POSSIBLE, CapabilityFlag.UPPER_LIMB_RESTRICTED)
    )
    assert " and " in text
    lowered = text.lower()
    for forbidden in ("not observed", "absent", "no communication"):
        assert forbidden not in lowered
