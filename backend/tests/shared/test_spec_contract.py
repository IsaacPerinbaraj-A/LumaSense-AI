"""Contract tests for the clinical specification and its generated mirrors.

Laptop-safe: pure logic, no database, no GPU, no network, no heavy imports.

These tests are the guard on build spec Section 2. They are deliberately blunt -
they assert the exact strings, the exact ordering and the exact counts the
protocol fixes, so a well-meaning edit cannot quietly change clinical meaning.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lumasense_shared import (
    ACTIVITIES,
    CAPABILITY_FLAGS,
    CLINICAL_VARIABLES,
    DISCLAIMER,
    DOMAIN_ORDER,
    DOMAINS,
    FEATURES,
    GROUPS,
    INTERVENTION_PRIORITIES_TITLE,
    NOT_PHYSICALLY_DEMONSTRABLE,
    QC_DIMENSIONS,
    RERECORD_MESSAGE,
    TIMEPOINTS,
    Activity,
    CapabilityFlag,
    Domain,
    DomainRating,
    OverallLevel,
    ParticipantGroup,
    QcSeverity,
    Role,
    Timepoint,
)

SHARED_ROOT = Path(__file__).resolve().parents[3] / "shared"


# --- 2.10 / 2.11 / 2.9 / 2.6: verbatim clinical wording ----------------------


@pytest.mark.laptop_safe
def test_disclaimer_is_verbatim() -> None:
    """Build spec 2.10: the disclaimer is reproduced character-for-character."""
    assert DISCLAIMER == "Decision support — not a replacement for clinical assessment."
    assert "—" in DISCLAIMER, "the disclaimer uses an em dash, not a hyphen"


@pytest.mark.laptop_safe
def test_intervention_priorities_title_is_verbatim_and_not_prescriptive() -> None:
    """Build spec 2.11: the heading is fixed and never phrased as a recommendation."""
    assert INTERVENTION_PRIORITIES_TITLE == "Suggested intervention priorities for SLP review"
    lowered = INTERVENTION_PRIORITIES_TITLE.lower()
    for forbidden in ("recommend", "prescrib", "treatment plan"):
        assert forbidden not in lowered


@pytest.mark.laptop_safe
def test_rerecord_message_is_verbatim() -> None:
    """Build spec 2.9: the parent sees exactly this sentence when QC fails."""
    assert RERECORD_MESSAGE == "Please record this activity again."


@pytest.mark.laptop_safe
def test_masked_label_is_verbatim() -> None:
    """Build spec 2.6: a masked behaviour is labelled, never implied to be absent."""
    assert NOT_PHYSICALLY_DEMONSTRABLE == "Not physically demonstrable"
    assert "not observed" not in NOT_PHYSICALLY_DEMONSTRABLE.lower()


# --- 2.1: the six domains ----------------------------------------------------


@pytest.mark.laptop_safe
def test_six_domains_in_fixed_order() -> None:
    """Build spec 2.1: six domains, in this order, everywhere."""
    assert [d.value for d in DOMAIN_ORDER] == [
        "requesting",
        "sharing",
        "rja",
        "intentionality",
        "imitation",
        "social_engagement",
    ]
    assert [DOMAINS[d].number for d in DOMAIN_ORDER] == [1, 2, 3, 4, 5, 6]


@pytest.mark.laptop_safe
def test_domain_labels_match_the_protocol() -> None:
    """The full domain labels are the ones the build spec fixes in 2.1."""
    assert DOMAINS[Domain.REQUESTING].label == "Requesting / Proto-imperative communication"
    assert DOMAINS[Domain.SHARING].label == "Sharing / Proto-declarative communication"
    assert DOMAINS[Domain.RJA].label == "Responding to Joint Attention (RJA)"
    assert DOMAINS[Domain.INTENTIONALITY].label == "Communicative Intentionality"
    assert DOMAINS[Domain.IMITATION].label == "Imitation / Symbolic Foundations"
    assert DOMAINS[Domain.SOCIAL_ENGAGEMENT].label == "Social Engagement"


# --- 2.2 / 2.3: scales -------------------------------------------------------


@pytest.mark.laptop_safe
def test_domain_rating_scale_is_zero_to_three() -> None:
    """Build spec 2.2: 0 not observed, 1 emerging, 2 developing, 3 established."""
    assert [int(r) for r in DomainRating] == [0, 1, 2, 3]
    assert int(DomainRating.NOT_OBSERVED) == 0
    assert int(DomainRating.ESTABLISHED) == 3


@pytest.mark.laptop_safe
def test_overall_level_scale_is_one_to_five() -> None:
    """Build spec 2.3: five ordinal levels with the provisional protocol labels."""
    assert [int(level) for level in OverallLevel] == [1, 2, 3, 4, 5]
    assert int(OverallLevel.PRE_INTENTIONAL) == 1
    assert int(OverallLevel.EMERGING_SPOKEN) == 5


@pytest.mark.laptop_safe
def test_overall_level_is_recorded_as_not_an_average() -> None:
    """Build spec 2.3: the overall level is explicitly not an average of the domains."""
    scales = json.loads((SHARED_ROOT / "spec" / "scales.json").read_text(encoding="utf-8"))
    overall = next(s for s in scales["scales"] if s["key"] == "overall_level")
    assert overall["not_an_average"] is True


# --- 2.4 / 2.7: groups and timepoints ----------------------------------------


@pytest.mark.laptop_safe
def test_three_participant_groups() -> None:
    """Build spec 2.4: G1 ID+CP, G2 ID+ASD, G3 ID+SLDD."""
    assert [g.value for g in ParticipantGroup] == ["g1", "g2", "g3"]
    assert GROUPS[ParticipantGroup.G1].label == "Intellectual Disability + Cerebral Palsy"
    assert GROUPS[ParticipantGroup.G2].label == (
        "Intellectual Disability + Autism Spectrum Disorder"
    )
    assert GROUPS[ParticipantGroup.G3].label == (
        "Intellectual Disability + Speech/Language Developmental Delay"
    )


@pytest.mark.laptop_safe
def test_timepoints_and_followup_offsets() -> None:
    """Build spec 2.7: baseline, m6, m12, at 0, 6 and 12 months."""
    assert [t.value for t in Timepoint] == ["baseline", "m6", "m12"]
    assert TIMEPOINTS[Timepoint.BASELINE].offset_months == 0
    assert TIMEPOINTS[Timepoint.M6].offset_months == 6
    assert TIMEPOINTS[Timepoint.M12].offset_months == 12
    assert TIMEPOINTS[Timepoint.BASELINE].is_ground_truth_source is False
    assert TIMEPOINTS[Timepoint.M6].is_ground_truth_source is True
    assert TIMEPOINTS[Timepoint.M12].is_ground_truth_source is True


# --- 2.5 / 2.6: clinical variables and capability flags ----------------------


@pytest.mark.laptop_safe
def test_nine_required_clinical_variables_in_order() -> None:
    """Build spec 2.5: nine variables, all required, in form order."""
    assert list(CLINICAL_VARIABLES) == [
        "age_months",
        "diagnosis_group",
        "developmental_level",
        "motor_status",
        "upper_limb_functional_status",
        "hearing_status",
        "vision_status",
        "current_communication_mode",
        "aac_use_access",
    ]
    assert all(info.required for info in CLINICAL_VARIABLES.values())


@pytest.mark.laptop_safe
def test_six_capability_flags_with_correct_polarity() -> None:
    """Build spec 2.6: six flags; upper_limb_restricted masks when TRUE."""
    assert [f.value for f in CapabilityFlag] == [
        "pointing_possible",
        "reaching_possible",
        "upper_limb_restricted",
        "vision_adequate",
        "hearing_adequate",
        "uses_aac",
    ]
    assert CAPABILITY_FLAGS[CapabilityFlag.POINTING_POSSIBLE].masks_when is False
    assert CAPABILITY_FLAGS[CapabilityFlag.UPPER_LIMB_RESTRICTED].masks_when is True
    assert CAPABILITY_FLAGS[CapabilityFlag.USES_AAC].masks_when is None
    assert CAPABILITY_FLAGS[CapabilityFlag.USES_AAC].role == "context"


# --- 2.8: the five-activity protocol -----------------------------------------


@pytest.mark.laptop_safe
def test_five_activities_with_protocol_titles() -> None:
    """Build spec 2.8: five activities, in protocol order, with the fixed titles."""
    assert [a.value for a in Activity] == ["a1", "a2", "a3", "a4", "a5"]
    assert ACTIVITIES[Activity.A1].title == "Response to Name & Social Orientation"
    assert ACTIVITIES[Activity.A2].title == "Toy Presentation, Sharing & Joint Attention"
    assert ACTIVITIES[Activity.A3].title == "Requesting a Desired Object"
    assert ACTIVITIES[Activity.A4].title == "Social Play, Turn-Taking & Imitation"
    assert ACTIVITIES[Activity.A5].title == "Naturalistic Free Play"


@pytest.mark.laptop_safe
@pytest.mark.parametrize("activity", list(Activity))
def test_activity_duration_windows_are_consistent(activity: Activity) -> None:
    """Every activity has a coherent min <= target <= max duration window."""
    info = ACTIVITIES[activity]
    assert 0 < info.min_duration_s <= info.target_duration_s <= info.max_duration_s


@pytest.mark.laptop_safe
def test_a1_forbids_touching_or_guiding_the_child() -> None:
    """Build spec 2.8 A1: the parent must not touch or physically guide the child."""
    lines = " ".join(
        ACTIVITIES[Activity.A1].parent_instructions + ACTIVITIES[Activity.A1].parent_warnings
    ).lower()
    assert "do not touch" in lines
    assert "guide" in lines


@pytest.mark.laptop_safe
def test_a5_contributes_to_all_six_domains() -> None:
    """Build spec 2.8 A5: naturalistic free play covers every domain."""
    assert set(ACTIVITIES[Activity.A5].primary_domains) == set(DOMAIN_ORDER)


@pytest.mark.laptop_safe
def test_total_protocol_duration_is_about_six_to_eight_minutes() -> None:
    """The five target durations sum to the protocol's stated 6-8 minutes."""
    total = sum(ACTIVITIES[a].target_duration_s for a in Activity)
    assert 360 <= total <= 480, f"protocol totals {total}s, expected 360-480s"


# --- 2.9: automatic video QC -------------------------------------------------


@pytest.mark.laptop_safe
def test_every_qc_dimension_from_the_spec_is_present() -> None:
    """Build spec 2.9: every named dimension is stored, across all four groups."""
    keys = {d.value for d in QC_DIMENSIONS}
    required = {
        "orientation",
        "duration",
        "integrity",
        "child_detected",
        "face_visible",
        "body_visible",
        "hands_visible",
        "lighting",
        "excessive_movement",
        "background_activity",
        "audio_available",
        "background_noise",
        "multiple_speakers",
    }
    assert required <= keys, f"missing QC dimensions: {sorted(required - keys)}"


@pytest.mark.laptop_safe
def test_qc_has_blocking_and_advisory_dimensions() -> None:
    """QC distinguishes failures that block analysis from advisory warnings."""
    severities = {info.severity for info in QC_DIMENSIONS.values()}
    assert severities == {QcSeverity.BLOCKING, QcSeverity.WARNING}


# --- 2.12: roles -------------------------------------------------------------


@pytest.mark.laptop_safe
def test_four_roles() -> None:
    """Build spec 2.12: parent, slp, researcher, admin."""
    assert [r.value for r in Role] == ["parent", "slp", "researcher", "admin"]


# --- feature schema v1 -------------------------------------------------------


@pytest.mark.laptop_safe
def test_every_domain_has_contributing_features() -> None:
    """No domain may be profiled without behavioural evidence."""
    for domain in DOMAIN_ORDER:
        contributing = [key for key, info in FEATURES.items() if domain in info.domains]
        assert contributing, f"no feature contributes to {domain.value}"


@pytest.mark.laptop_safe
@pytest.mark.parametrize("activity", list(Activity))
def test_every_activity_yields_features(activity: Activity) -> None:
    """Every activity in the protocol produces behavioural features."""
    extracted = [key for key, info in FEATURES.items() if info.activity == activity.value]
    assert extracted, f"no features are extracted from {activity.value}"


@pytest.mark.laptop_safe
def test_feature_keys_are_namespaced_by_part() -> None:
    """A feature key is prefixed with the activity part it comes from."""
    for key, info in FEATURES.items():
        prefix = key.split(".", maxsplit=1)[0]
        expected = "session" if info.part.value == "session" else info.part.value
        assert prefix == expected, f"{key} is namespaced {prefix!r}, expected {expected!r}"
