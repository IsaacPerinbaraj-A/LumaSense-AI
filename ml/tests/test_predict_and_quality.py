"""Tests for LumaSense Predict, the ordinal machinery, and model quality.

Laptop-safe: pure logic, no GPU, no network, no scikit-learn.

The quality tests are deliberately blunt regression guards. They do not assert
that the models are clinically valid - they cannot, the cohort is synthetic - but
they do assert that the demo bundle has not silently degraded into something that
looks confident and says nothing.
"""

from __future__ import annotations

import pytest

from lumasense_ml import load_predict_bundle, load_profile_bundle
from lumasense_ml.contracts import FeatureVector, PredictionRequest, ProfileRequest
from lumasense_ml.evaluate import evaluate_predict, evaluate_profile, quadratic_weighted_kappa
from lumasense_ml.ordinal import MIN_AVAILABLE_WEIGHT_RATIO, BinaryModel, OrdinalModel
from lumasense_ml.synthetic import generate_cohort
from lumasense_shared import DISCLAIMER, DOMAIN_ORDER, PredictionHorizon
from lumasense_shared.generated.constants import RatingSource, Timepoint
from lumasense_shared.schemas import OverallLevelEntry

COHORT = generate_cohort(24, seed_prefix="test-predict", code_prefix="TSP")


def _request(index: int, horizon: PredictionHorizon) -> PredictionRequest:
    """A prediction request for one synthetic participant."""
    participant = COHORT[index]
    return PredictionRequest(
        participant_code=participant.participant_code,
        feature_sets=participant.feature_sets,
        baseline=participant.baseline,
        slp_ratings=participant.domain_ratings,
        slp_overall_level=OverallLevelEntry(
            timepoint=Timepoint.BASELINE,
            level=participant.overall_level,
            source=RatingSource.SLP,
        ),
        horizon=horizon,
    )


# --- the ordinal machinery ---------------------------------------------------


def _toy_ordinal() -> OrdinalModel:
    """A tiny two-feature ordinal model, for exercising the masking correction."""
    return OrdinalModel(
        name="toy",
        version="test",
        classes=(0, 1, 2, 3),
        feature_names=("a", "b"),
        weights=(1.0, 1.0),
        thresholds=(-1.0, 0.0, 1.0),
        means=(0.0, 0.0),
        scales=(1.0, 1.0),
    )


@pytest.mark.laptop_safe
def test_class_probabilities_form_a_distribution() -> None:
    """Probabilities are non-negative and sum to one."""
    probabilities = _toy_ordinal().class_probabilities({"a": 0.5, "b": -0.5})
    assert len(probabilities) == 4
    assert all(p >= 0 for p in probabilities)
    assert abs(sum(probabilities) - 1.0) < 1e-9


@pytest.mark.laptop_safe
def test_masked_features_are_dropped_not_imputed() -> None:
    """A masked feature must not contribute a value of any kind.

    The renormalisation means a child scored on half the features lands on the
    same scale as one scored on all of them, rather than being dragged toward the
    intercept - which is what imputing a population mean would do.
    """
    model = _toy_ordinal()
    both = model.score({"a": 2.0, "b": 2.0})
    one = model.score({"a": 2.0, "b": None})

    assert both.available_features == 2
    assert one.available_features == 1
    assert one.available_weight_ratio == pytest.approx(0.5)
    # Half the evidence, same position on the scale - not half the score.
    assert one.score == pytest.approx(both.score)


@pytest.mark.laptop_safe
def test_prediction_is_withheld_when_too_much_is_masked() -> None:
    """Below the weight-mass floor, the model declines rather than guessing."""
    model = OrdinalModel(
        name="toy",
        version="test",
        classes=(0, 1, 2, 3),
        feature_names=tuple(f"f{i}" for i in range(10)),
        weights=tuple([1.0] * 10),
        thresholds=(-1.0, 0.0, 1.0),
        means=tuple([0.0] * 10),
        scales=tuple([1.0] * 10),
    )
    values: dict[str, float | None] = {f"f{i}": None for i in range(10)}
    values["f0"] = 1.0  # 10% of the weight mass, below the floor

    predicted, confidence, probabilities = model.predict(values)
    assert MIN_AVAILABLE_WEIGHT_RATIO > 0.1
    assert predicted is None
    assert confidence == 0.0
    assert probabilities == ()


@pytest.mark.laptop_safe
def test_ordinal_interval_is_contiguous_and_contains_the_prediction() -> None:
    """The uncertainty band is an ordinal range, not an arbitrary set."""
    model = _toy_ordinal()
    values = {"a": 0.3, "b": 0.2}
    predicted, _, _ = model.predict(values)
    band = model.interval(values, coverage=0.8)
    assert band is not None
    assert band[0] <= predicted <= band[1]  # type: ignore[operator]


@pytest.mark.laptop_safe
def test_ordinal_model_rejects_unsorted_thresholds() -> None:
    """Descending cut points would silently invert the class ordering."""
    with pytest.raises(ValueError, match="ascending"):
        OrdinalModel(
            name="bad",
            version="test",
            classes=(0, 1, 2),
            feature_names=("a",),
            weights=(1.0,),
            thresholds=(1.0, -1.0),
            means=(0.0,),
            scales=(1.0,),
        )


@pytest.mark.laptop_safe
def test_models_round_trip_through_json() -> None:
    """The shipped artifacts are plain JSON, not pickles."""
    ordinal = _toy_ordinal()
    assert OrdinalModel.from_dict(ordinal.to_dict()) == ordinal

    binary = BinaryModel(
        name="toy",
        version="test",
        feature_names=("a",),
        weights=(0.5,),
        intercept=-0.2,
        means=(0.0,),
        scales=(1.0,),
        calibration_quantile=0.1,
    )
    assert BinaryModel.from_dict(binary.to_dict()) == binary


@pytest.mark.laptop_safe
def test_loading_a_binary_model_as_ordinal_is_rejected() -> None:
    """Bundle kinds are checked, so a mismatched artifact fails loudly."""
    binary = BinaryModel(
        name="toy",
        version="test",
        feature_names=("a",),
        weights=(0.5,),
        intercept=0.0,
        means=(0.0,),
        scales=(1.0,),
    )
    with pytest.raises(ValueError, match="expected an ordinal model"):
        OrdinalModel.from_dict(binary.to_dict())


# --- LumaSense Predict -------------------------------------------------------


@pytest.mark.laptop_safe
@pytest.mark.parametrize("horizon", [PredictionHorizon.M6, PredictionHorizon.M12])
def test_prediction_covers_all_six_domains_and_carries_the_disclaimer(
    horizon: PredictionHorizon,
) -> None:
    """Build spec 2.7 and 2.10."""
    model = load_predict_bundle(horizon.value)
    result = model.predict(_request(0, horizon))
    assert tuple(entry.domain for entry in result.domains) == DOMAIN_ORDER
    assert result.disclaimer == DISCLAIMER
    assert result.horizon is horizon


@pytest.mark.laptop_safe
def test_wrong_horizon_is_rejected() -> None:
    """An m6 bundle must not silently answer an m12 question."""
    from lumasense_ml.contracts import InsufficientEvidenceError

    model = load_predict_bundle("m6")
    with pytest.raises(InsufficientEvidenceError, match="predicts m6"):
        model.predict(_request(0, PredictionHorizon.M12))


@pytest.mark.laptop_safe
def test_a_domain_at_the_ceiling_reports_no_probability() -> None:
    """A child already Established cannot improve, so the question does not apply."""
    model = load_predict_bundle("m6")
    found_ceiling = False
    for index in range(len(COHORT)):
        result = model.predict(_request(index, PredictionHorizon.M6))
        for entry in result.domains:
            if entry.at_ceiling:
                found_ceiling = True
                assert entry.probability is None
    if not found_ceiling:
        pytest.skip("no participant in this cohort has an Established domain")


@pytest.mark.laptop_safe
def test_masked_domains_carry_no_probability() -> None:
    """Build spec 2.6 applies to the prognosis as much as to the profile."""
    model = load_predict_bundle("m6")
    for index in range(len(COHORT)):
        for entry in model.predict(_request(index, PredictionHorizon.M6)).domains:
            if entry.masked_by:
                assert entry.probability is None


@pytest.mark.laptop_safe
def test_probabilities_are_bounded_and_intervals_contain_them() -> None:
    """A conformal interval that excludes its own estimate is meaningless."""
    for horizon in (PredictionHorizon.M6, PredictionHorizon.M12):
        model = load_predict_bundle(horizon.value)
        for index in range(len(COHORT)):
            result = model.predict(_request(index, horizon))
            if result.p_improve_overall is not None:
                assert 0.0 <= result.p_improve_overall <= 1.0
                if result.overall_lower is not None and result.overall_upper is not None:
                    assert result.overall_lower <= result.p_improve_overall <= result.overall_upper


@pytest.mark.laptop_safe
def test_low_confidence_predictions_are_flagged_for_the_ui() -> None:
    """The UI must be able to warn explicitly on a low-confidence prognosis."""
    model = load_predict_bundle("m6")
    results = [model.predict(_request(i, PredictionHorizon.M6)) for i in range(len(COHORT))]
    assert any(r.is_low_confidence for r in results), (
        "no prediction fell in the low-confidence band; the warning path would "
        "never be exercised"
    )


# --- quality regression guards -----------------------------------------------


@pytest.mark.laptop_safe
def test_profile_agreement_has_not_degraded() -> None:
    """The demo Profile bundle still agrees substantially with ground truth.

    Not a claim of clinical validity - the cohort is synthetic. It is a guard
    against a refactor quietly turning the models into noise while every other
    test still passes.
    """
    metrics = evaluate_profile(cohort_size=120, seed_prefix="test-quality")
    assert metrics, "evaluation produced no metrics"

    for metric in metrics:
        assert metric.exact >= 0.55, f"{metric.label} exact agreement fell to {metric.exact:.1%}"
        assert (
            metric.within_one >= 0.85
        ), f"{metric.label} within-one fell to {metric.within_one:.1%}"
        assert (
            metric.weighted_kappa >= 0.60
        ), f"{metric.label} kappa fell to {metric.weighted_kappa}"


@pytest.mark.laptop_safe
def test_reported_confidence_tracks_actual_accuracy() -> None:
    """A model that is 70% accurate must not report 95% confidence.

    Overconfidence is the failure mode a clinician cannot detect from the screen,
    so it is held as a test rather than left to the calibration constant's comment.
    """
    for metric in evaluate_profile(cohort_size=120, seed_prefix="test-quality"):
        assert abs(metric.calibration_gap) <= 0.15, (
            f"{metric.label} reports confidence {metric.mean_confidence:.3f} "
            f"against accuracy {metric.exact:.3f}"
        )


@pytest.mark.laptop_safe
def test_prognostic_models_are_calibrated_even_though_skill_is_small() -> None:
    """The prognostic demo models must at least be honestly calibrated.

    Their discrimination is deliberately weak: there is no real follow-up data,
    and the synthetic outcome process is largely noise. What must hold is that the
    stated probabilities match observed frequencies, so the numbers are not
    actively misleading.
    """
    for metric in evaluate_predict(cohort_size=150, seed_prefix="test-quality"):
        assert 0.0 <= metric.mean_probability <= 1.0
        assert abs(metric.mean_probability - metric.base_rate) <= 0.12, (
            f"{metric.label} predicts a mean of {metric.mean_probability:.3f} "
            f"against a base rate of {metric.base_rate:.3f}"
        )
        assert metric.skill >= -0.05, f"{metric.label} scores worse than the base rate"


@pytest.mark.laptop_safe
def test_weighted_kappa_matches_known_cases() -> None:
    """The agreement statistic itself is correct."""
    classes = (0, 1, 2, 3)
    assert quadratic_weighted_kappa([0, 1, 2, 3], [0, 1, 2, 3], classes) == 1.0
    # Systematically two classes off is much worse than perfect.
    assert quadratic_weighted_kappa([2, 3, 0, 1], [0, 1, 2, 3], classes) < 0.0


@pytest.mark.laptop_safe
def test_synthetic_cohort_exercises_the_masking_path() -> None:
    """The demo models are fitted on masked data, not on a clean cohort.

    If no synthetic child had a capability limitation, the masking correction
    would never be exercised during fitting and the demo would prove nothing about
    the case it exists for.
    """
    cohort = generate_cohort(80, seed_prefix="test-masking", code_prefix="TSM")
    limited = [
        participant
        for participant in cohort
        if not participant.baseline.capability_flags.pointing_possible
        or not participant.baseline.capability_flags.vision_adequate
        or not participant.baseline.capability_flags.hearing_adequate
    ]
    assert len(limited) >= 5, f"only {len(limited)} of 80 synthetic children had a limitation"

    masked_features = [
        feature_set
        for participant in limited
        for feature_set in participant.feature_sets
        if feature_set.masked_keys
    ]
    assert masked_features, "no synthetic feature set carried a masked feature"


@pytest.mark.laptop_safe
def test_profile_and_prediction_round_trip_through_json() -> None:
    """AI payloads survive serialisation, as the API will need them to."""
    from lumasense_shared.schemas import PredictionResult, ProfileResult

    participant = COHORT[0]
    profile = load_profile_bundle().profile(
        ProfileRequest(
            participant_code=participant.participant_code,
            feature_sets=participant.feature_sets,
            baseline=participant.baseline,
        )
    )
    assert ProfileResult.model_validate(profile.model_dump()) == profile

    prediction = load_predict_bundle("m6").predict(_request(0, PredictionHorizon.M6))
    assert PredictionResult.model_validate(prediction.model_dump()) == prediction


@pytest.mark.laptop_safe
def test_feature_vector_masks_what_the_capability_flags_forbid() -> None:
    """Engineering carries masking through from the pipeline to the model."""
    from lumasense_ml.engineering import build_feature_vector

    limited = next((p for p in COHORT if not p.baseline.capability_flags.pointing_possible), None)
    if limited is None:
        pytest.skip("no motor-limited participant in this cohort")

    vector: FeatureVector = build_feature_vector(limited.feature_sets, limited.baseline)
    assert vector.masked_names
    for name in vector.masked_names:
        assert vector.values[name] is None
