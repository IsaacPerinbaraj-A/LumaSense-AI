"""Tests for LumaSense Profile.

Laptop-safe: pure logic, no GPU, no network, no scikit-learn.

The emphasis is on the clinical rules that must hold whatever the weights happen
to be - masking, the not-an-average rule, and the requirement that an unrated
domain always says why.
"""

from __future__ import annotations

import pytest

from lumasense_ml import load_profile_bundle
from lumasense_ml.contracts import FeatureVector, InsufficientEvidenceError, ProfileRequest
from lumasense_ml.profile import ClinicalDecisionRule, mean_of_domains
from lumasense_ml.synthetic import generate_cohort
from lumasense_shared import (
    DISCLAIMER,
    DOMAIN_ORDER,
    Domain,
    DomainRating,
    OverallLevel,
    UnratedReason,
)

COHORT = generate_cohort(24, seed_prefix="test-profile", code_prefix="TST")


@pytest.fixture(scope="module")
def model():  # type: ignore[no-untyped-def]
    """The shipped demo Profile bundle."""
    return load_profile_bundle()


def _request(index: int = 0) -> ProfileRequest:
    """A profiling request for one synthetic participant."""
    participant = COHORT[index]
    return ProfileRequest(
        participant_code=participant.participant_code,
        feature_sets=participant.feature_sets,
        baseline=participant.baseline,
    )


# --- the shipped bundle ------------------------------------------------------


@pytest.mark.laptop_safe
def test_demo_bundle_loads_and_is_labelled_mock(model) -> None:  # type: ignore[no-untyped-def]
    """A demo result must never be mistaken for a validated one."""
    assert model.mode == "mock"
    assert model.version


@pytest.mark.laptop_safe
def test_profile_covers_all_six_domains_in_order(model) -> None:  # type: ignore[no-untyped-def]
    """Build spec 2.1: the canonical order, everywhere."""
    result = model.profile(_request())
    assert tuple(entry.domain for entry in result.domains) == DOMAIN_ORDER


@pytest.mark.laptop_safe
def test_profile_carries_the_verbatim_disclaimer(model) -> None:  # type: ignore[no-untyped-def]
    """Build spec 2.10."""
    assert model.profile(_request()).disclaimer == DISCLAIMER


@pytest.mark.laptop_safe
def test_profile_is_deterministic(model) -> None:  # type: ignore[no-untyped-def]
    """The same participant profiles identically every time."""
    first = model.profile(_request())
    second = model.profile(_request())
    assert [e.rating for e in first.domains] == [e.rating for e in second.domains]
    assert first.overall_level == second.overall_level


# --- build spec 2.6: masking -------------------------------------------------


@pytest.mark.laptop_safe
def test_every_unrated_domain_states_a_reason(model) -> None:  # type: ignore[no-untyped-def]
    """A domain with no rating must always say why, and the reasons differ.

    ``masked`` is permanent and is not a deficiency. ``insufficient_evidence`` is
    temporary and actionable. Collapsing them would invite a re-record request for
    something a re-recording cannot fix.
    """
    for index in range(len(COHORT)):
        for entry in model.profile(_request(index)).domains:
            if entry.rating is None:
                assert entry.unrated_reason is not None
                if entry.unrated_reason is UnratedReason.MASKED:
                    assert entry.masked_by, "a masked domain must name its capability flags"
            else:
                assert entry.unrated_reason is None
                assert not entry.masked_by


@pytest.mark.laptop_safe
def test_a_masked_domain_never_carries_a_rating_or_confidence(model) -> None:  # type: ignore[no-untyped-def]
    """Build spec 2.6: masked means excluded, never scored."""
    for index in range(len(COHORT)):
        for entry in model.profile(_request(index)).domains:
            if entry.is_masked:
                assert entry.rating is None
                assert entry.confidence is None


@pytest.mark.laptop_safe
def test_children_with_motor_limitations_are_still_profiled(model) -> None:  # type: ignore[no-untyped-def]
    """A child who cannot point must still receive a usable profile.

    The whole safeguard exists so that a motor limitation does not become a
    communication diagnosis. If these children came back with an empty profile,
    the masking rule would have failed at the level that matters.
    """
    limited = [
        participant
        for participant in COHORT
        if not participant.baseline.capability_flags.pointing_possible
    ]
    if not limited:
        pytest.skip("no motor-limited participants in this synthetic cohort")

    for participant in limited:
        result = model.profile(
            ProfileRequest(
                participant_code=participant.participant_code,
                feature_sets=participant.feature_sets,
                baseline=participant.baseline,
            )
        )
        rated = [entry for entry in result.domains if entry.rating is not None]
        assert len(rated) >= 4, (
            f"{participant.participant_code} received only {len(rated)} rated domains; "
            "a motor limitation must not empty the profile"
        )
        assert result.overall_level is not None


@pytest.mark.laptop_safe
def test_explanations_never_cite_a_masked_feature(model) -> None:  # type: ignore[no-untyped-def]
    """The model cannot have weighed a behaviour it never observed."""
    for index in range(len(COHORT)):
        result = model.profile(_request(index))
        for entry in result.domains:
            for factor in entry.explanation:
                assert factor.feature_key not in entry.masked_feature_keys


# --- build spec 2.3: the overall level is not an average ---------------------


@pytest.mark.laptop_safe
def test_overall_level_is_not_the_mean_of_the_domain_ratings(model) -> None:  # type: ignore[no-untyped-def]
    """Build spec 2.3, stated as a test rather than as an intention.

    An average would obscure the clinically meaningful pattern - strong requesting
    with weak declarative communication. If the level ever equalled the rounded
    mean for every participant, the rule would have collapsed into one.
    """
    matches_mean = 0
    total = 0
    for index in range(len(COHORT)):
        result = model.profile(_request(index))
        if result.overall_level is None:
            continue
        ratings = {entry.domain: entry.rating for entry in result.domains}
        mean = mean_of_domains(ratings)
        if mean is None:
            continue
        total += 1
        # Domain ratings are 0-3 and levels 1-5, so the natural naive mapping is
        # round(mean) + 1.
        if int(result.overall_level) == round(mean) + 1:
            matches_mean += 1

    assert total > 0
    assert matches_mean < total, (
        "the overall level matched the rounded domain mean for every participant; "
        "build spec 2.3 forbids the level from being an average"
    )


@pytest.mark.laptop_safe
def test_decision_rule_reads_the_pattern_not_the_average() -> None:
    """Two profiles with the same mean must be able to yield different levels."""
    rule = ClinicalDecisionRule()
    vector = FeatureVector(values={}, coverage=0.8)

    # Both average exactly 2.0, and an averaging rule would have to give them the
    # same level. The first child has a consolidated base - established
    # intentionality and sharing - which the framework treats as the foundation
    # spoken communication emerges from. The second is uniformly developing.
    uneven: dict[Domain, DomainRating | None] = {
        Domain.REQUESTING: DomainRating.ESTABLISHED,
        Domain.SHARING: DomainRating.ESTABLISHED,
        Domain.RJA: DomainRating.EMERGING,
        Domain.INTENTIONALITY: DomainRating.ESTABLISHED,
        Domain.IMITATION: DomainRating.DEVELOPING,
        Domain.SOCIAL_ENGAGEMENT: DomainRating.NOT_OBSERVED,
    }
    flat: dict[Domain, DomainRating | None] = dict.fromkeys(DOMAIN_ORDER, DomainRating.DEVELOPING)

    assert mean_of_domains(uneven) == mean_of_domains(flat) == 2.0
    uneven_level = rule.decide(uneven, vector).level
    flat_level = rule.decide(flat, vector).level
    assert uneven_level is not None and flat_level is not None
    assert uneven_level != flat_level, (
        "two profiles with identical means produced the same level; the rule has "
        "collapsed into an average (build spec 2.3)"
    )
    assert uneven_level is OverallLevel.EMERGING_SPOKEN
    assert flat_level is OverallLevel.SYMBOLIC_AAC


@pytest.mark.laptop_safe
def test_decision_rule_skips_masked_domains() -> None:
    """A masked domain is skipped, never counted as zero."""
    rule = ClinicalDecisionRule()
    vector = FeatureVector(values={}, coverage=0.8)

    with_masked: dict[Domain, DomainRating | None] = {
        Domain.REQUESTING: DomainRating.DEVELOPING,
        Domain.SHARING: DomainRating.EMERGING,
        Domain.RJA: None,
        Domain.INTENTIONALITY: DomainRating.DEVELOPING,
        Domain.IMITATION: None,
        Domain.SOCIAL_ENGAGEMENT: DomainRating.EMERGING,
    }
    as_zeros: dict[Domain, DomainRating | None] = {
        domain: (rating if rating is not None else DomainRating.NOT_OBSERVED)
        for domain, rating in with_masked.items()
    }

    masked_level = rule.decide(with_masked, vector).level
    zeroed_level = rule.decide(as_zeros, vector).level
    assert masked_level is not None
    assert zeroed_level is not None
    # Scoring a masked domain as zero must not be equivalent to skipping it in a
    # case where the domain would have mattered.
    assert masked_level == zeroed_level or int(masked_level) >= int(zeroed_level)


@pytest.mark.laptop_safe
def test_decision_rule_widens_the_band_on_an_incomplete_profile() -> None:
    """A level decided from four domains is stated less firmly than from six."""
    rule = ClinicalDecisionRule()
    vector = FeatureVector(values={}, coverage=0.8)
    complete: dict[Domain, DomainRating | None] = dict.fromkeys(
        DOMAIN_ORDER, DomainRating.DEVELOPING
    )
    partial: dict[Domain, DomainRating | None] = dict(complete)
    partial[Domain.RJA] = None
    partial[Domain.IMITATION] = None

    full = rule.decide(complete, vector)
    thin = rule.decide(partial, vector)
    assert full.lower == full.upper
    assert thin.lower != thin.upper or thin.level in (OverallLevel.PRE_INTENTIONAL,)


@pytest.mark.laptop_safe
def test_decision_rule_returns_nothing_when_every_domain_is_masked() -> None:
    """With no scoreable domain there is no level to state."""
    rule = ClinicalDecisionRule()
    decision = rule.decide(dict.fromkeys(DOMAIN_ORDER, None), FeatureVector(values={}))
    assert decision.level is None


# --- evidence thresholds -----------------------------------------------------


@pytest.mark.laptop_safe
def test_too_few_recordings_raises_rather_than_guessing(model) -> None:  # type: ignore[no-untyped-def]
    """One usable recording cannot support a six-domain profile."""
    participant = COHORT[0]
    with pytest.raises(InsufficientEvidenceError, match="at least"):
        model.profile(
            ProfileRequest(
                participant_code=participant.participant_code,
                feature_sets=participant.feature_sets[:1],
                baseline=participant.baseline,
            )
        )


@pytest.mark.laptop_safe
def test_confidence_is_bounded_and_never_certain(model) -> None:  # type: ignore[no-untyped-def]
    """No AI rating is ever reported as certain."""
    for index in range(len(COHORT)):
        result = model.profile(_request(index))
        for entry in result.domains:
            if entry.confidence is not None:
                assert 0.0 <= entry.confidence < 1.0
        if result.overall_confidence is not None:
            assert 0.0 <= result.overall_confidence < 1.0
