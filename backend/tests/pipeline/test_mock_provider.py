"""Tests for the mock provider (build spec 1.4, 2.6, 2.8, 2.9).

Laptop-safe: pure logic, no GPU, no network, no heavy imports.

Mock mode is not a stub. It is the mode the entire system runs in on a CPU-only
machine, and the mode the web app and the demo data are reviewed against, so it
carries the same clinical guarantees as real mode.
"""

from __future__ import annotations

import pytest

from lumasense_pipeline import AnalysisRequest, PipelineConfig, VideoRef, get_provider
from lumasense_pipeline.mock import MockAnalysisProvider, UnknownScenarioError
from lumasense_pipeline.orchestrator import analyse
from lumasense_shared import (
    ACTIVITIES,
    FEATURES,
    RERECORD_MESSAGE,
    Activity,
    AnalysisMode,
    CapabilityFlag,
    QcOutcome,
)
from lumasense_shared.masking import CapabilityProfile

PERMISSIVE = CapabilityProfile.permissive()

#: A child with cerebral palsy: clear communicative intent, no pointing or reaching.
CP_PROFILE = CapabilityProfile(
    pointing_possible=False,
    reaching_possible=False,
    upper_limb_restricted=True,
)


def make_request(
    activity: Activity = Activity.A3,
    *,
    video_id: str = "vid-0001",
    participant_code: str = "MUL-0001",
    capabilities: CapabilityProfile = PERMISSIVE,
    scenario: str | None = None,
    duration_s: float | None = None,
) -> AnalysisRequest:
    """Build an analysis request with sensible recording metadata."""
    info = ACTIVITIES[activity]
    return AnalysisRequest(
        video=VideoRef(
            video_id=video_id,
            participant_code=participant_code,
            activity=activity,
            duration_s=duration_s if duration_s is not None else float(info.target_duration_s),
            width=1920,
            height=1080,
            fps=30.0,
            has_audio=True,
        ),
        capabilities=capabilities,
        scenario=scenario,
    )


@pytest.fixture
def provider() -> MockAnalysisProvider:
    """A mock provider with default configuration."""
    return MockAnalysisProvider(PipelineConfig())


# --- the mode switch ---------------------------------------------------------


@pytest.mark.laptop_safe
def test_factory_returns_the_mock_provider_by_default() -> None:
    """An unconfigured process must never try to load GPU models."""
    assert get_provider(PipelineConfig()).mode is AnalysisMode.MOCK


@pytest.mark.laptop_safe
def test_legacy_mode_alias_is_accepted() -> None:
    """The protocol's MULCOM_MODE name still works (docs/CLINICAL_DECISIONS 1.2)."""
    from lumasense_pipeline import resolve_mode

    assert resolve_mode({"MULCOM_MODE": "real"}) is AnalysisMode.REAL
    assert resolve_mode({"LUMASENSE_MODE": "mock", "MULCOM_MODE": "real"}) is AnalysisMode.MOCK


@pytest.mark.laptop_safe
def test_unknown_mode_is_rejected() -> None:
    """A typo in the mode must fail loudly, not silently pick one."""
    from lumasense_pipeline import ConfigError, resolve_mode

    with pytest.raises(ConfigError, match="not a valid mode"):
        resolve_mode({"LUMASENSE_MODE": "gpu"})


# --- determinism -------------------------------------------------------------


@pytest.mark.laptop_safe
@pytest.mark.parametrize("activity", list(Activity))
def test_output_is_deterministic_per_video(
    provider: MockAnalysisProvider, activity: Activity
) -> None:
    """The same video id always produces the same features and QC."""
    request = make_request(activity, video_id=f"det-{activity.value}")
    assert provider.extract_features(request).values == provider.extract_features(request).values
    first, second = provider.run_qc(request), provider.run_qc(request)
    assert [d.outcome for d in first.dimensions] == [d.outcome for d in second.dimensions]


@pytest.mark.laptop_safe
def test_different_videos_produce_different_output(provider: MockAnalysisProvider) -> None:
    """Determinism must not collapse into every child looking identical."""
    a = provider.extract_features(make_request(video_id="v-a", participant_code="MUL-0001"))
    b = provider.extract_features(make_request(video_id="v-b", participant_code="MUL-0002"))
    assert a.values != b.values


@pytest.mark.laptop_safe
def test_a_participant_is_consistent_across_their_activities(
    provider: MockAnalysisProvider,
) -> None:
    """A participant's five recordings describe one child, not five.

    Latent ability is seeded from the participant code, so a child who requests
    well in A3 should not look pre-intentional in A5.
    """
    strong = "MUL-0003"
    a3 = provider.extract_features(
        make_request(Activity.A3, video_id="c-a3", participant_code=strong)
    )
    a5 = provider.extract_features(
        make_request(Activity.A5, video_id="c-a5", participant_code=strong)
    )
    # Both activities measure requesting; a coherent child shows it in both or
    # neither, rather than at opposite extremes.
    a3_requesting = a3.values["a3.reach.count"] or 0
    a5_requesting = a5.values["a5.reach.count"] or 0
    assert (a3_requesting > 0) == (a5_requesting > 0)


# --- the feature contract ----------------------------------------------------


@pytest.mark.laptop_safe
@pytest.mark.parametrize("activity", list(Activity))
def test_features_cover_exactly_the_activity_schema(
    provider: MockAnalysisProvider, activity: Activity
) -> None:
    """Mock output obeys the closed feature schema, like real output."""
    features = provider.extract_features(make_request(activity, video_id=f"sch-{activity.value}"))
    expected = {key for key, info in FEATURES.items() if info.activity in (activity.value, "any")}
    assert set(features.values) == expected


@pytest.mark.laptop_safe
def test_features_are_tagged_as_mock(provider: MockAnalysisProvider) -> None:
    """A demo result must never be mistaken for a real one."""
    assert provider.extract_features(make_request()).mode == "mock"


# --- capability masking (build spec 2.6) -------------------------------------


@pytest.mark.laptop_safe
def test_masked_features_are_null_not_zero(provider: MockAnalysisProvider) -> None:
    """The core safeguard holds in mock mode too."""
    features = provider.extract_features(make_request(Activity.A3, capabilities=CP_PROFILE))

    assert features.values["a3.point.count"] is None
    assert features.values["a3.reach.count"] is None
    assert "a3.point.count" in features.masked_keys
    assert CapabilityFlag.POINTING_POSSIBLE in features.masked_reasons["a3.point.count"]


@pytest.mark.laptop_safe
def test_modality_independent_features_survive_masking(
    provider: MockAnalysisProvider,
) -> None:
    """A child who cannot point can still be scored on requesting.

    This is the whole point of the safeguard: the request is still measured, via
    vocalization and movement toward the object.
    """
    features = provider.extract_features(make_request(Activity.A3, capabilities=CP_PROFILE))

    assert features.values["a3.vocalization.count"] is not None
    assert features.values["a3.movement_toward_object.count"] is not None
    assert features.values["a3.request.latency_first_s"] is not None


@pytest.mark.laptop_safe
def test_capability_flags_do_not_change_the_underlying_child(
    provider: MockAnalysisProvider,
) -> None:
    """Masking removes observations, it does not lower the child's ability.

    Every feature that survives masking must be identical to what the same child
    produced without the restriction. If masking changed the surviving values, the
    system would be recording a motor impairment as reduced communication.
    """
    unrestricted = provider.extract_features(make_request(Activity.A3, capabilities=PERMISSIVE))
    restricted = provider.extract_features(make_request(Activity.A3, capabilities=CP_PROFILE))

    for key, value in restricted.values.items():
        if value is None:
            continue
        assert value == unrestricted.values[key], f"masking altered {key}"


# --- QC ----------------------------------------------------------------------


@pytest.mark.laptop_safe
def test_qc_report_covers_every_dimension(provider: MockAnalysisProvider) -> None:
    """Build spec 2.9: every dimension is stored and displayed."""
    from lumasense_shared import QC_DIMENSIONS

    report = provider.run_qc(make_request())
    assert {d.dimension for d in report.dimensions} == set(QC_DIMENSIONS)


@pytest.mark.laptop_safe
@pytest.mark.parametrize(
    ("scenario", "dimension"),
    [
        ("qc_failed_lighting", "lighting"),
        ("qc_failed_orientation", "orientation"),
        ("qc_failed_face", "face_visible"),
        ("qc_failed_duration", "duration"),
        ("qc_failed_audio", "audio_available"),
    ],
)
def test_forced_failure_scenarios_fail_the_named_dimension(
    provider: MockAnalysisProvider, scenario: str, dimension: str
) -> None:
    """Fixtures can request a specific edge state rather than hoping for one."""
    report = provider.run_qc(make_request(Activity.A2, scenario=scenario))
    assert not report.overall_pass
    assert dimension in {d.value for d in report.failed_blocking_dimensions}


@pytest.mark.laptop_safe
def test_warning_scenarios_do_not_block_analysis(provider: MockAnalysisProvider) -> None:
    """An advisory warning is recorded and displayed, but never blocks."""
    report = provider.run_qc(make_request(scenario="qc_warning_noise"))
    assert report.overall_pass
    assert any(d.outcome is QcOutcome.WARN for d in report.dimensions)


@pytest.mark.laptop_safe
def test_a1_marks_hands_visible_not_applicable(provider: MockAnalysisProvider) -> None:
    """A1 does not need hands, so the dimension is recorded as not applicable."""
    report = provider.run_qc(make_request(Activity.A1))
    hands = next(d for d in report.dimensions if d.dimension.value == "hands_visible")
    assert hands.outcome is QcOutcome.NOT_APPLICABLE


@pytest.mark.laptop_safe
def test_restricted_upper_limb_never_fails_the_hands_dimension(
    provider: MockAnalysisProvider,
) -> None:
    """A child who cannot use their hands is not failed for not showing them."""
    for index in range(40):
        report = provider.run_qc(
            make_request(Activity.A3, video_id=f"hands-{index}", capabilities=CP_PROFILE)
        )
        hands = next(d for d in report.dimensions if d.dimension.value == "hands_visible")
        assert hands.outcome is not QcOutcome.FAIL


@pytest.mark.laptop_safe
def test_unknown_scenario_fails_loudly(provider: MockAnalysisProvider) -> None:
    """A typo in a fixture must not silently produce a healthy recording."""
    with pytest.raises(UnknownScenarioError, match="unknown mock scenario"):
        provider.run_qc(make_request(scenario="qc_failed_gravity"))


@pytest.mark.laptop_safe
def test_qc_failure_rate_is_a_realistic_tail() -> None:
    """Enough failures to exercise the UI, few enough to look like real data."""
    provider = MockAnalysisProvider(PipelineConfig())
    activities: list[Activity] = list(Activity)
    failures = sum(
        not provider.run_qc(
            make_request(
                activities[index % 5],
                video_id=f"rate-{index:04d}",
                participant_code=f"MUL-{index // 5:04d}",
            )
        ).overall_pass
        for index in range(300)
    )
    assert 0.05 <= failures / 300 <= 0.35, f"QC failure rate {failures / 300:.1%} is unrealistic"


# --- orchestration -----------------------------------------------------------


@pytest.mark.laptop_safe
def test_orchestrator_stops_at_a_qc_failure(provider: MockAnalysisProvider) -> None:
    """A failed recording is never analysed, and the parent gets the exact message."""
    outcome = analyse(make_request(scenario="qc_failed_lighting"), provider)

    assert not outcome.succeeded
    assert outcome.features is None
    assert outcome.rerecord_requested
    assert outcome.parent_message == RERECORD_MESSAGE == "Please record this activity again."
    assert outcome.parent_hints


@pytest.mark.laptop_safe
def test_orchestrator_extracts_features_when_qc_passes(
    provider: MockAnalysisProvider,
) -> None:
    """A usable recording produces features and requests no re-record."""
    outcome = analyse(make_request(scenario="typical", video_id="ok-1"), provider)

    assert outcome.succeeded
    assert outcome.features is not None
    assert not outcome.rerecord_requested
    assert outcome.parent_message is None
