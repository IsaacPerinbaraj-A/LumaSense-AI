"""Tests for the specification loader, validator and code generators.

Laptop-safe: pure logic, no database, no GPU, no network.

The most important test here is :func:`test_generated_files_are_up_to_date`. The
build spec requires the clinical model to be defined once and mirrored into three
languages, never hand-duplicated - that guarantee is only real if a spec edit
without a regeneration fails the build.
"""

from __future__ import annotations

import copy
import json
import unicodedata
from pathlib import Path

import pytest
from packages.shared.codegen import generate as generate_module
from packages.shared.codegen.loader import (
    SPEC_DIR,
    Spec,
    SpecError,
    load_spec,
    translatable_keys,
    validate,
)
from packages.shared.codegen.render import screaming

SHARED_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = SHARED_ROOT.parents[1]


@pytest.fixture(scope="module")
def spec() -> Spec:
    """The loaded, validated specification."""
    return load_spec()


def _mutated(spec: Spec, **replacements: object) -> Spec:
    """Return a deep copy of ``spec`` with some documents replaced."""
    fields = {
        name: copy.deepcopy(getattr(spec, name))
        for name in (
            "meta",
            "wording",
            "roles",
            "domains",
            "scales",
            "groups",
            "timepoints",
            "capability_flags",
            "clinical_variables",
            "statuses",
            "activities",
            "qc",
            "features",
            "translations",
        )
    }
    fields.update(replacements)
    return Spec(digest=spec.digest, **fields)


# --- the staleness guard -----------------------------------------------------


@pytest.mark.laptop_safe
def test_generated_files_are_up_to_date() -> None:
    """Every generated mirror matches the specification.

    If this fails, someone edited ``packages/shared/spec`` without running::

        python packages/shared/codegen/generate.py
    """
    stale = [
        path.relative_to(REPO_ROOT).as_posix()
        for path, text in generate_module.build_outputs().items()
        if not path.is_file() or path.read_text(encoding="utf-8") != text
    ]
    assert not stale, (
        f"stale generated files: {stale}. " "Run: python packages/shared/codegen/generate.py"
    )


@pytest.mark.laptop_safe
def test_generation_is_deterministic() -> None:
    """Two runs of the generator produce byte-identical output."""
    first = generate_module.build_outputs()
    second = generate_module.build_outputs()
    assert first == second


@pytest.mark.laptop_safe
def test_generated_files_are_marked_do_not_edit() -> None:
    """Every generated artefact says so, and says how to regenerate it."""
    for path, text in generate_module.build_outputs().items():
        if path.suffix == ".json":
            continue
        assert "DO NOT EDIT" in text, f"{path.name} lacks a do-not-edit banner"
        assert "packages/shared/codegen/generate.py" in text


# --- specification integrity -------------------------------------------------


@pytest.mark.laptop_safe
def test_spec_loads_and_validates(spec: Spec) -> None:
    """The shipped specification is internally consistent."""
    assert spec.digest
    assert len(spec.domain_list) == 6
    assert len(spec.activity_list) == 5
    assert len(spec.flag_list) == 6
    assert len(spec.feature_list) > 100


@pytest.mark.laptop_safe
def test_spec_files_are_nfc_normalised() -> None:
    """Spec text is canonically normalised, so string comparisons are reliable.

    Tamil combining marks in particular have more than one byte representation;
    an unnormalised catalogue would compare unequal to the same visible text.
    """
    paths = list(SPEC_DIR.glob("*.json")) + list((SPEC_DIR / "i18n").glob("*.json"))
    offenders = [
        path.name
        for path in paths
        if (text := path.read_text(encoding="utf-8")) != unicodedata.normalize("NFC", text)
    ]
    assert not offenders, f"spec files are not NFC-normalised: {offenders}"


@pytest.mark.laptop_safe
def test_validator_rejects_a_reordered_domain_list(spec: Spec) -> None:
    """The canonical domain order is enforced, not merely documented."""
    domains = copy.deepcopy(spec.domains)
    domains["domains"][0], domains["domains"][1] = domains["domains"][1], domains["domains"][0]
    with pytest.raises(SpecError, match="domains must be exactly"):
        validate(_mutated(spec, domains=domains))


@pytest.mark.laptop_safe
def test_validator_rejects_edited_verbatim_wording(spec: Spec) -> None:
    """The contractual strings cannot be reworded through the spec file."""
    wording = copy.deepcopy(spec.wording)
    wording["strings"][0]["en"] = "Decision support - not a replacement for clinical assessment."
    with pytest.raises(SpecError, match="must be exactly"):
        validate(_mutated(spec, wording=wording))


@pytest.mark.laptop_safe
def test_validator_rejects_a_context_flag_that_masks(spec: Spec) -> None:
    """``uses_aac`` is context only; making it mask is rejected."""
    flags = copy.deepcopy(spec.capability_flags)
    uses_aac = next(f for f in flags["flags"] if f["key"] == "uses_aac")
    uses_aac["masks_when"] = False
    with pytest.raises(SpecError, match="may never mask"):
        validate(_mutated(spec, capability_flags=flags))


@pytest.mark.laptop_safe
def test_validator_rejects_a_feature_referencing_an_unknown_capability_tag(spec: Spec) -> None:
    """A feature cannot require a capability requirement that does not exist."""
    features = copy.deepcopy(spec.features)
    features["features"][10]["requires"] = ["requires_telepathy"]
    with pytest.raises(SpecError, match="unknown capability tag"):
        validate(_mutated(spec, features=features))


@pytest.mark.laptop_safe
def test_validator_rejects_a_domain_with_no_features(spec: Spec) -> None:
    """A domain must have behavioural evidence or profiling it is meaningless."""
    features = copy.deepcopy(spec.features)
    for feature in features["features"]:
        feature["domains"] = [d for d in feature["domains"] if d != "rja"]
    with pytest.raises(SpecError, match="no feature contributes to domain 'rja'"):
        validate(_mutated(spec, features=features))


@pytest.mark.laptop_safe
def test_validator_rejects_an_out_of_range_rating_scale(spec: Spec) -> None:
    """The 0-3 domain rating scale cannot be widened through the spec."""
    scales = copy.deepcopy(spec.scales)
    rating = next(s for s in scales["scales"] if s["key"] == "domain_rating")
    rating["values"].append(
        {"value": 4, "key": "mastered", "label": "Mastered", "color_token": "x"}
    )
    with pytest.raises(SpecError, match="domain_rating values must be 0..3"):
        validate(_mutated(spec, scales=scales))


@pytest.mark.laptop_safe
def test_validator_rejects_an_inconsistent_activity_duration(spec: Spec) -> None:
    """Min <= target <= max is enforced for every activity."""
    activities = copy.deepcopy(spec.activities)
    activities["activities"][0]["min_duration_s"] = 999
    with pytest.raises(SpecError, match="inconsistent duration window"):
        validate(_mutated(spec, activities=activities))


@pytest.mark.laptop_safe
def test_validator_rejects_a_duplicate_qc_failure_code(spec: Spec) -> None:
    """QC failure codes are machine-readable identifiers and must be unique."""
    qc = copy.deepcopy(spec.qc)
    qc["dimension_groups"][0]["dimensions"][1]["failure_code"] = qc["dimension_groups"][0][
        "dimensions"
    ][0]["failure_code"]
    with pytest.raises(SpecError, match="duplicate QC failure code"):
        validate(_mutated(spec, qc=qc))


@pytest.mark.laptop_safe
def test_validator_rejects_an_undeclared_video_status_transition(spec: Spec) -> None:
    """A status machine cannot transition to a status that does not exist."""
    statuses = copy.deepcopy(spec.statuses)
    video = next(e for e in statuses["enums"] if e["key"] == "video_status")
    video["transitions"][0]["to"] = ["teleported"]
    with pytest.raises(SpecError, match="transition to unknown status"):
        validate(_mutated(spec, statuses=statuses))


# --- translation coverage ----------------------------------------------------


@pytest.mark.laptop_safe
def test_tamil_covers_every_translatable_key(spec: Spec) -> None:
    """EN/TA parity: the Tamil catalogue covers the inventory exactly."""
    inventory = set(translatable_keys(spec))
    tamil = set(spec.translations["ta"])
    assert tamil == inventory
    assert len(inventory) > 200


@pytest.mark.laptop_safe
def test_validator_rejects_a_missing_translation(spec: Spec) -> None:
    """A spec string added without a Tamil translation fails the build."""
    translations = copy.deepcopy(spec.translations)
    translations["ta"].pop("wording.disclaimer")
    with pytest.raises(SpecError, match="missing"):
        validate(_mutated(spec, translations=translations))


@pytest.mark.laptop_safe
def test_validator_rejects_an_unknown_translation_key(spec: Spec) -> None:
    """A stale translation left behind after a spec deletion fails the build."""
    translations = copy.deepcopy(spec.translations)
    translations["ta"]["wording.obsolete"] = "x"
    with pytest.raises(SpecError, match="unknown keys"):
        validate(_mutated(spec, translations=translations))


@pytest.mark.laptop_safe
def test_emitted_catalogues_are_sorted_and_complete(spec: Spec) -> None:
    """Both catalogues carry the same keys, in sorted order, for stable diffs."""
    outputs = generate_module.build_outputs()
    english = json.loads(outputs[generate_module.I18N_DIR / "en.json"])
    tamil = json.loads(outputs[generate_module.I18N_DIR / "ta.json"])
    assert set(english) == set(tamil) == set(translatable_keys(spec))
    assert list(english) == sorted(english)
    assert list(tamil) == sorted(tamil)


@pytest.mark.laptop_safe
def test_tamil_is_actually_tamil() -> None:
    """Catch a translation catalogue that silently fell back to English."""
    tamil = json.loads((SHARED_ROOT / "generated" / "i18n" / "ta.json").read_text(encoding="utf-8"))
    tamil_block = [value for value in tamil.values() if any("஀" <= ch <= "௿" for ch in value)]
    assert len(tamil_block) / len(tamil) > 0.9, "most Tamil strings should contain Tamil script"


# --- renderers ---------------------------------------------------------------


@pytest.mark.laptop_safe
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("qc_pending", "QC_PENDING"),
        ("DomainKey", "DOMAIN_KEY"),
        ("QcDimensionGroupKey", "QC_DIMENSION_GROUP_KEY"),
        ("a1", "A1"),
        ("aac_high_tech", "AAC_HIGH_TECH"),
    ],
)
def test_screaming_handles_snake_and_pascal(value: str, expected: str) -> None:
    """Identifier rendering is stable for both spec keys and type names."""
    assert screaming(value) == expected


@pytest.mark.laptop_safe
def test_check_mode_passes_on_a_clean_tree() -> None:
    """``generate.py --check`` is the CI guard and must pass as committed."""
    assert generate_module.main(["--check"]) == 0
