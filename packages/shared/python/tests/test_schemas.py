"""Tests for the shared Pydantic schemas.

Laptop-safe: pure logic, no database, no GPU, no network.

The emphasis is on what must be *impossible* to represent: a rating outside 0-3,
a level outside 1-5, a partial rating set, a masked domain carrying a score, an
AI payload without its disclaimer.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from lumasense_shared import (
    DISCLAIMER,
    DOMAIN_ORDER,
    INTERVENTION_PRIORITIES_TITLE,
    REPORT_TITLE,
    Activity,
    CapabilityFlag,
    CapabilityProfile,
    Domain,
    DomainRating,
    OverallLevel,
    ParticipantGroup,
    PredictionHorizon,
    QcOutcome,
    RatingSource,
    Timepoint,
    UnratedReason,
)
from lumasense_shared.generated.constants import (
    QC_DIMENSIONS,
    AacUseAccess,
    CurrentCommunicationMode,
    DevelopmentalLevel,
    HearingStatus,
    MotorStatus,
    UpperLimbFunctionalStatus,
    VisionStatus,
)
from lumasense_shared.schemas import (
    BehaviouralFeatureSet,
    CapabilityFlagSet,
    ClinicalBaseline,
    DomainImprovementProbability,
    DomainProfileResult,
    DomainRatingEntry,
    DomainRatingSet,
    PredictionResult,
    ProfileResult,
    QcDimensionResult,
    QcReport,
    ReportSnapshot,
    confidence_band,
    format_participant_code,
    is_valid_participant_code,
)

PERMISSIVE_FLAGS = CapabilityFlagSet(
    pointing_possible=True,
    reaching_possible=True,
    upper_limb_restricted=False,
    vision_adequate=True,
    hearing_adequate=True,
    uses_aac=False,
)


def _full_rating_set(timepoint: Timepoint = Timepoint.BASELINE) -> DomainRatingSet:
    return DomainRatingSet(
        timepoint=timepoint,
        ratings=tuple(
            DomainRatingEntry(domain=domain, rating=DomainRating.DEVELOPING)
            for domain in DOMAIN_ORDER
        ),
    )


def _profile(**overrides: object) -> ProfileResult:
    domains = tuple(
        DomainProfileResult(domain=domain, rating=DomainRating.EMERGING, confidence=0.8)
        for domain in DOMAIN_ORDER
    )
    kwargs: dict[str, object] = {
        "participant_code": "MUL-0001",
        "domains": domains,
        "overall_level": OverallLevel.INTENTIONAL_PRE_SYMBOLIC,
        "overall_confidence": 0.72,
        "capability_flags": PERMISSIVE_FLAGS,
        "model_version": "profile-demo-1",
    }
    kwargs.update(overrides)
    return ProfileResult(**kwargs)  # type: ignore[arg-type]


# --- participant codes -------------------------------------------------------


@pytest.mark.laptop_safe
def test_participant_code_formatting_and_validation() -> None:
    """Codes are pseudonymous, zero-padded and prefix-configurable."""
    assert format_participant_code(1, "MUL") == "MUL-0001"
    assert format_participant_code(1234, "MUL") == "MUL-1234"
    assert is_valid_participant_code("MUL-0001")
    assert not is_valid_participant_code("MUL-1")
    assert not is_valid_participant_code("child_ravi")


# --- clinical ----------------------------------------------------------------


@pytest.mark.laptop_safe
def test_domain_rating_rejects_values_outside_zero_to_three() -> None:
    """Build spec 2.2: a rating outside 0-3 must be impossible."""
    with pytest.raises(ValidationError):
        DomainRatingEntry(domain=Domain.REQUESTING, rating=4)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        DomainRatingEntry(domain=Domain.REQUESTING, rating=-1)  # type: ignore[arg-type]


@pytest.mark.laptop_safe
def test_rating_set_requires_all_six_domains_in_canonical_order() -> None:
    """A profile is never built from a half-filled rating form."""
    partial = tuple(
        DomainRatingEntry(domain=domain, rating=DomainRating.EMERGING)
        for domain in DOMAIN_ORDER[:5]
    )
    with pytest.raises(ValidationError):
        DomainRatingSet(timepoint=Timepoint.BASELINE, ratings=partial)

    reordered = tuple(
        DomainRatingEntry(domain=domain, rating=DomainRating.EMERGING)
        for domain in reversed(DOMAIN_ORDER)
    )
    with pytest.raises(ValidationError, match="canonical order"):
        DomainRatingSet(timepoint=Timepoint.BASELINE, ratings=reordered)


@pytest.mark.laptop_safe
def test_rating_set_lookup() -> None:
    """A complete rating set can be read back by domain."""
    ratings = _full_rating_set()
    assert ratings.rating_for(Domain.RJA) is DomainRating.DEVELOPING
    assert list(ratings.as_mapping()) == list(DOMAIN_ORDER)


@pytest.mark.laptop_safe
def test_clinical_baseline_requires_at_least_one_communication_mode() -> None:
    """Build spec 2.5: all nine variables are required, including the mode list."""
    with pytest.raises(ValidationError):
        ClinicalBaseline(
            age_months=42,
            diagnosis_group=ParticipantGroup.G1,
            developmental_level=DevelopmentalLevel.MODERATE,
            motor_status=MotorStatus.DEPENDENT,
            upper_limb_functional_status=UpperLimbFunctionalStatus.LIMITED_FUNCTION,
            hearing_status=HearingStatus.ADEQUATE,
            vision_status=VisionStatus.ADEQUATE,
            current_communication_mode=(),
            aac_use_access=AacUseAccess.NONE,
            capability_flags=PERMISSIVE_FLAGS,
        )


@pytest.mark.laptop_safe
def test_clinical_baseline_converts_to_a_capability_profile() -> None:
    """The baseline is the source of the flags the masking rule uses."""
    baseline = ClinicalBaseline(
        age_months=42,
        diagnosis_group=ParticipantGroup.G1,
        developmental_level=DevelopmentalLevel.MODERATE,
        motor_status=MotorStatus.DEPENDENT,
        upper_limb_functional_status=UpperLimbFunctionalStatus.NO_FUNCTIONAL_USE,
        hearing_status=HearingStatus.ADEQUATE,
        vision_status=VisionStatus.ADEQUATE,
        current_communication_mode=(
            CurrentCommunicationMode.EYE_GAZE,
            CurrentCommunicationMode.VOCALIZATION,
        ),
        aac_use_access=AacUseAccess.IN_ACTIVE_USE,
        capability_flags=CapabilityFlagSet(
            pointing_possible=False,
            reaching_possible=False,
            upper_limb_restricted=True,
            vision_adequate=True,
            hearing_adequate=True,
            uses_aac=True,
        ),
    )
    profile = baseline.capability_flags.to_profile()
    assert isinstance(profile, CapabilityProfile)
    assert profile.pointing_possible is False
    assert profile.uses_aac is True


@pytest.mark.laptop_safe
def test_clinical_baseline_rejects_duplicate_communication_modes() -> None:
    """A repeated communication mode is a data-entry error, not a valid baseline."""
    with pytest.raises(ValidationError, match="must not repeat"):
        ClinicalBaseline(
            age_months=30,
            diagnosis_group=ParticipantGroup.G2,
            developmental_level=DevelopmentalLevel.SEVERE,
            motor_status=MotorStatus.INDEPENDENT,
            upper_limb_functional_status=UpperLimbFunctionalStatus.FUNCTIONAL_BOTH_HANDS,
            hearing_status=HearingStatus.ADEQUATE,
            vision_status=VisionStatus.ADEQUATE,
            current_communication_mode=(
                CurrentCommunicationMode.EYE_GAZE,
                CurrentCommunicationMode.EYE_GAZE,
            ),
            aac_use_access=AacUseAccess.NONE,
            capability_flags=PERMISSIVE_FLAGS,
        )


# --- QC ----------------------------------------------------------------------


def _qc_report(**failures: QcOutcome) -> QcReport:
    return QcReport(
        activity=Activity.A2,
        dimensions=tuple(
            QcDimensionResult(
                dimension=dimension,
                outcome=failures.get(dimension.value, QcOutcome.PASS),
            )
            for dimension in QC_DIMENSIONS
        ),
    )


@pytest.mark.laptop_safe
def test_qc_report_requires_every_dimension() -> None:
    """Build spec 2.9: every dimension is stored and displayed - none may be dropped."""
    with pytest.raises(ValidationError, match="missing"):
        QcReport(
            activity=Activity.A1,
            dimensions=(
                QcDimensionResult(dimension=next(iter(QC_DIMENSIONS)), outcome=QcOutcome.PASS),
            ),
        )


@pytest.mark.laptop_safe
def test_qc_passes_when_only_advisory_dimensions_fail() -> None:
    """A warning is recorded and displayed, but never blocks analysis."""
    report = _qc_report(background_noise=QcOutcome.FAIL)
    assert report.overall_pass is True
    assert report.failed_blocking_dimensions == ()
    assert report.failure_reasons


@pytest.mark.laptop_safe
def test_qc_fails_when_a_blocking_dimension_fails() -> None:
    """A blocking failure stops analysis and yields a parent-facing hint."""
    report = _qc_report(lighting=QcOutcome.FAIL)
    assert report.overall_pass is False
    assert [d.value for d in report.failed_blocking_dimensions] == ["lighting"]
    assert report.parent_hints


@pytest.mark.laptop_safe
def test_qc_results_group_the_way_the_drawer_renders_them() -> None:
    """The QC drawer shows all four dimension groups."""
    grouped = _qc_report().results_by_group()
    assert {group.value for group in grouped} == {"video", "child", "environment", "audio"}
    assert all(results for results in grouped.values())


# --- features ----------------------------------------------------------------


@pytest.mark.laptop_safe
def test_feature_set_masks_through_from_raw() -> None:
    """The supported constructor applies masking rather than trusting the caller."""
    features = BehaviouralFeatureSet.from_raw(
        activity=Activity.A3,
        raw_values={"a3.point.count": 0.0, "a3.vocalization.count": 3.0},
        profile=CapabilityProfile(pointing_possible=False),
    )
    assert features.values["a3.point.count"] is None
    assert features.values["a3.vocalization.count"] == 3.0
    assert features.masked_keys == ("a3.point.count",)
    assert features.scoreable_keys == ("a3.vocalization.count",)


@pytest.mark.laptop_safe
def test_feature_set_rejects_a_masked_feature_carrying_a_value() -> None:
    """The safeguard is enforced at the schema boundary, not only in the masker."""
    with pytest.raises(ValidationError, match="never 0"):
        BehaviouralFeatureSet(
            activity=Activity.A3,
            values={"a3.point.count": 0.0},
            masked_keys=("a3.point.count",),
        )


@pytest.mark.laptop_safe
def test_feature_set_rejects_features_from_another_activity() -> None:
    """A5 features cannot be attached to an A1 video."""
    with pytest.raises(ValidationError, match="do not belong to activity"):
        BehaviouralFeatureSet(activity=Activity.A1, values={"a5.point.count": 2.0})


@pytest.mark.laptop_safe
def test_feature_set_rejects_undeclared_features() -> None:
    """Schema v1 is a closed contract."""
    with pytest.raises(ValidationError, match="undeclared feature keys"):
        BehaviouralFeatureSet(activity=Activity.A1, values={"a1.made.up": 1.0})


@pytest.mark.laptop_safe
def test_feature_set_accepts_session_features_for_any_activity() -> None:
    """Session metadata is activity-independent."""
    features = BehaviouralFeatureSet(
        activity=Activity.A1,
        values={"session.duration_analysed_s": 61.0, "a1.response.count": 2.0},
    )
    assert features.values["session.duration_analysed_s"] == 61.0


# --- AI results --------------------------------------------------------------


@pytest.mark.laptop_safe
def test_profile_carries_the_verbatim_disclaimer() -> None:
    """Build spec 2.10: every AI output carries the disclaimer."""
    profile = _profile()
    assert profile.disclaimer == DISCLAIMER
    assert profile.model_dump()["disclaimer"] == DISCLAIMER


@pytest.mark.laptop_safe
def test_ai_payloads_round_trip_through_model_dump() -> None:
    """Computed clinical wording does not break re-validation."""
    profile = _profile()
    assert ProfileResult.model_validate(profile.model_dump()) == profile


@pytest.mark.laptop_safe
def test_masked_domain_must_not_carry_a_rating() -> None:
    """Build spec 2.6: a masked domain reports why, never a score."""
    with pytest.raises(ValidationError, match="must not carry a rating"):
        DomainProfileResult(
            domain=Domain.REQUESTING,
            rating=DomainRating.NOT_OBSERVED,
            masked_by=(CapabilityFlag.POINTING_POSSIBLE,),
        )


@pytest.mark.laptop_safe
def test_unrated_domain_must_explain_itself() -> None:
    """A domain with no rating and no reason is a bug, not an empty state."""
    with pytest.raises(ValidationError, match="no rating and no reason"):
        DomainProfileResult(domain=Domain.REQUESTING, rating=None)


@pytest.mark.laptop_safe
def test_masked_domain_must_name_the_responsible_flag() -> None:
    """A masked domain without a flag tells the SLP nothing actionable."""
    with pytest.raises(ValidationError, match="names no"):
        DomainProfileResult(
            domain=Domain.REQUESTING,
            rating=None,
            unrated_reason=UnratedReason.MASKED,
        )


@pytest.mark.laptop_safe
def test_insufficient_evidence_is_distinct_from_masking() -> None:
    """Thin evidence is temporary and actionable; masking is neither."""
    thin = DomainProfileResult(
        domain=Domain.RJA,
        rating=None,
        unrated_reason=UnratedReason.INSUFFICIENT_EVIDENCE,
    )
    assert thin.needs_more_evidence
    assert not thin.is_masked


@pytest.mark.laptop_safe
def test_masked_domain_is_reported_as_masked_not_zero() -> None:
    """The masked case is representable, and reads as a physical limit."""
    entry = DomainProfileResult(
        domain=Domain.REQUESTING,
        rating=None,
        unrated_reason=UnratedReason.MASKED,
        masked_by=(CapabilityFlag.POINTING_POSSIBLE, CapabilityFlag.REACHING_POSSIBLE),
        masked_feature_keys=("a3.point.count", "a3.reach.count"),
    )
    assert entry.is_masked is True
    assert entry.needs_more_evidence is False
    assert entry.rating is None


@pytest.mark.laptop_safe
def test_profile_requires_all_six_domains_in_order() -> None:
    """A profile is complete and canonically ordered, or it is invalid."""
    with pytest.raises(ValidationError):
        _profile(
            domains=tuple(
                DomainProfileResult(domain=d, rating=DomainRating.EMERGING, confidence=0.5)
                for d in DOMAIN_ORDER[:5]
            )
        )


@pytest.mark.laptop_safe
def test_profile_uncertainty_band_must_contain_the_prediction() -> None:
    """An uncertainty band that excludes its own point estimate is meaningless."""
    with pytest.raises(ValidationError, match="must contain"):
        _profile(
            overall_level=OverallLevel.EMERGING_SPOKEN,
            overall_uncertainty_band=(
                OverallLevel.PRE_INTENTIONAL,
                OverallLevel.INTENTIONAL_PRE_SYMBOLIC,
            ),
        )


@pytest.mark.laptop_safe
def test_confidence_bands_partition_the_probability_range() -> None:
    """Every probability lands in exactly one band, with no gap at the boundaries."""
    assert confidence_band(0.0) == "low"
    assert confidence_band(0.49) == "low"
    assert confidence_band(0.5) == "moderate"
    assert confidence_band(0.74) == "moderate"
    assert confidence_band(0.75) == "high"
    assert confidence_band(1.0) == "high"


@pytest.mark.laptop_safe
def test_low_confidence_prediction_is_flagged_for_the_ui() -> None:
    """The UI must be able to warn explicitly on a low-confidence prediction."""
    prediction = PredictionResult(
        participant_code="MUL-0002",
        horizon=PredictionHorizon.M6,
        p_improve_overall=0.31,
        domains=tuple(
            DomainImprovementProbability(domain=d, probability=0.3) for d in DOMAIN_ORDER
        ),
        model_version="predict-demo-1",
    )
    assert prediction.is_low_confidence is True
    assert prediction.disclaimer == DISCLAIMER


@pytest.mark.laptop_safe
def test_prediction_interval_must_contain_the_point_estimate() -> None:
    """A conformal interval that excludes its point estimate is invalid."""
    with pytest.raises(ValidationError, match="must contain"):
        DomainImprovementProbability(domain=Domain.RJA, probability=0.9, lower=0.1, upper=0.5)


@pytest.mark.laptop_safe
def test_report_snapshot_carries_the_fixed_titles() -> None:
    """Build spec 2.10 and 2.11, plus the report title from Section 6."""
    snapshot = ReportSnapshot(
        participant_code="MUL-0003",
        generated_at=datetime(2026, 8, 24, 9, 30, tzinfo=UTC),
        timepoint=Timepoint.BASELINE,
        slp_ratings=_full_rating_set(),
        strengths=(Domain.REQUESTING,),
        areas_requiring_support=(Domain.RJA, Domain.SHARING),
        intervention_priorities=(Domain.RJA, Domain.SHARING),
    )
    assert snapshot.title == REPORT_TITLE == "LumaSense AI Communication Report"
    assert snapshot.disclaimer == DISCLAIMER
    assert snapshot.intervention_priorities_title == INTERVENTION_PRIORITIES_TITLE


@pytest.mark.laptop_safe
def test_report_snapshot_rejects_a_domain_that_is_both_strength_and_gap() -> None:
    """A domain cannot be reported as both a strength and an area requiring support."""
    with pytest.raises(ValidationError, match="cannot be both"):
        ReportSnapshot(
            participant_code="MUL-0004",
            generated_at=datetime(2026, 8, 24, 9, 30, tzinfo=UTC),
            timepoint=Timepoint.M6,
            strengths=(Domain.RJA,),
            areas_requiring_support=(Domain.RJA,),
        )


@pytest.mark.laptop_safe
def test_schemas_reject_unexpected_fields() -> None:
    """Clinical payloads never carry undeclared data."""
    with pytest.raises(ValidationError):
        DomainRatingEntry(
            domain=Domain.REQUESTING,
            rating=DomainRating.EMERGING,
            source=RatingSource.SLP,
            notes="unexpected",  # type: ignore[call-arg]
        )
