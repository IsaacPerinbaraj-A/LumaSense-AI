"""Load, validate and hash the LumaSense AI clinical specification.

``packages/shared/spec/*.json`` is the single source of truth for every clinical
constant in the system (build spec Section 2). This module is the only place that
reads it. Everything else - the Python, TypeScript and Dart emitters, and the
message catalogues - consumes the validated :class:`Spec` produced here.

The loader deliberately depends on nothing outside the standard library so it can
run on the dev laptop, in CI, and inside any container without installing
anything.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

SPEC_DIR: Final[Path] = Path(__file__).resolve().parent.parent / "spec"
I18N_DIR: Final[Path] = SPEC_DIR / "i18n"

#: Spec documents, in load order. Every one of these must exist.
SPEC_FILES: Final[tuple[str, ...]] = (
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
    "features_v1",
)

#: Verbatim clinical strings. The English side is contractual: these exact
#: characters are asserted here, in the shared Python package, and in the web and
#: mobile test suites (build spec 2.6, 2.9, 2.10, 2.11).
REQUIRED_WORDING: Final[dict[str, str]] = {
    "disclaimer": "Decision support — not a replacement for clinical assessment.",
    "intervention_priorities_title": "Suggested intervention priorities for SLP review",
    "rerecord_message": "Please record this activity again.",
    "not_physically_demonstrable": "Not physically demonstrable",
}

#: The six communication domains, in their one canonical order (build spec 2.1).
REQUIRED_DOMAIN_KEYS: Final[tuple[str, ...]] = (
    "requesting",
    "sharing",
    "rja",
    "intentionality",
    "imitation",
    "social_engagement",
)

#: The six capability flags, in their canonical order (build spec 2.6).
REQUIRED_CAPABILITY_FLAGS: Final[tuple[str, ...]] = (
    "pointing_possible",
    "reaching_possible",
    "upper_limb_restricted",
    "vision_adequate",
    "hearing_adequate",
    "uses_aac",
)

#: The nine baseline clinical variables, in form order (build spec 2.5).
REQUIRED_CLINICAL_VARIABLES: Final[tuple[str, ...]] = (
    "age_months",
    "diagnosis_group",
    "developmental_level",
    "motor_status",
    "upper_limb_functional_status",
    "hearing_status",
    "vision_status",
    "current_communication_mode",
    "aac_use_access",
)

#: The five protocol activities (build spec 2.8).
REQUIRED_ACTIVITY_KEYS: Final[tuple[str, ...]] = ("a1", "a2", "a3", "a4", "a5")

#: The three assessment timepoints (build spec 2.7).
REQUIRED_TIMEPOINTS: Final[tuple[str, ...]] = ("baseline", "m6", "m12")


class SpecError(RuntimeError):
    """The specification is internally inconsistent.

    Raised with every problem found, not just the first, so a spec edit can be
    corrected in one pass.
    """


@dataclass(frozen=True, slots=True)
class Spec:
    """A loaded, validated clinical specification."""

    meta: dict[str, Any]
    wording: dict[str, Any]
    roles: dict[str, Any]
    domains: dict[str, Any]
    scales: dict[str, Any]
    groups: dict[str, Any]
    timepoints: dict[str, Any]
    capability_flags: dict[str, Any]
    clinical_variables: dict[str, Any]
    statuses: dict[str, Any]
    activities: dict[str, Any]
    qc: dict[str, Any]
    features: dict[str, Any]
    translations: dict[str, dict[str, str]] = field(default_factory=dict)
    digest: str = ""

    # -- convenience accessors -------------------------------------------------

    @property
    def domain_list(self) -> list[dict[str, Any]]:
        """The six domains in canonical order."""
        return list(self.domains["domains"])

    @property
    def activity_list(self) -> list[dict[str, Any]]:
        """The five activities in protocol order."""
        return list(self.activities["activities"])

    @property
    def feature_list(self) -> list[dict[str, Any]]:
        """Every declared behavioural feature."""
        return list(self.features["features"])

    @property
    def flag_list(self) -> list[dict[str, Any]]:
        """The six capability flags in canonical order."""
        return list(self.capability_flags["flags"])

    @property
    def capability_tags(self) -> list[dict[str, Any]]:
        """Named capability requirements referenced by features."""
        return list(self.capability_flags["capability_tags"]["tags"])

    @property
    def status_enums(self) -> list[dict[str, Any]]:
        """Every status enumeration."""
        return list(self.statuses["enums"])

    @property
    def qc_groups(self) -> list[dict[str, Any]]:
        """The four QC dimension groups."""
        return list(self.qc["dimension_groups"])

    def scale(self, key: str) -> dict[str, Any]:
        """Return one scale by key.

        Raises:
            KeyError: if no scale with that key is declared.
        """
        for scale in self.scales["scales"]:
            if scale["key"] == key:
                return dict(scale)
        raise KeyError(key)

    def wording_of(self, key: str) -> str:
        """Return one verbatim English string by key.

        Raises:
            KeyError: if no such string is declared.
        """
        for entry in self.wording["strings"]:
            if entry["key"] == key:
                return str(entry["en"])
        raise KeyError(key)


def load_spec(spec_dir: Path = SPEC_DIR) -> Spec:
    """Read every spec document, validate it, and return it with a content digest.

    Args:
        spec_dir: directory holding the spec JSON documents.

    Returns:
        The validated specification.

    Raises:
        SpecError: if a document is missing, unparseable or inconsistent.
    """
    raw: dict[str, Any] = {}
    for name in SPEC_FILES:
        path = spec_dir / f"{name}.json"
        if not path.is_file():
            raise SpecError(f"missing spec document: {path}")
        try:
            raw[name] = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:  # pragma: no cover - developer error
            raise SpecError(f"{path} is not valid JSON: {exc}") from exc

    translations: dict[str, dict[str, str]] = {}
    i18n_dir = spec_dir / "i18n"
    if i18n_dir.is_dir():
        for path in sorted(i18n_dir.glob("*.json")):
            catalogue = json.loads(path.read_text(encoding="utf-8"))
            translations[path.stem] = dict(catalogue["messages"])

    spec = Spec(
        meta=raw["meta"],
        wording=raw["wording"],
        roles=raw["roles"],
        domains=raw["domains"],
        scales=raw["scales"],
        groups=raw["groups"],
        timepoints=raw["timepoints"],
        capability_flags=raw["capability_flags"],
        clinical_variables=raw["clinical_variables"],
        statuses=raw["statuses"],
        activities=raw["activities"],
        qc=raw["qc"],
        features=raw["features_v1"],
        translations=translations,
        digest=_digest(spec_dir),
    )
    validate(spec)
    return spec


def _digest(spec_dir: Path) -> str:
    """Return a stable sha256 over every spec input, for staleness detection."""
    hasher = hashlib.sha256()
    paths = [spec_dir / f"{name}.json" for name in SPEC_FILES]
    i18n_dir = spec_dir / "i18n"
    if i18n_dir.is_dir():
        paths.extend(sorted(i18n_dir.glob("*.json")))
    for path in paths:
        hasher.update(path.name.encode("utf-8"))
        hasher.update(path.read_bytes())
    return hasher.hexdigest()[:16]


def translatable_keys(spec: Spec) -> dict[str, str]:
    """Return every translatable dotted key mapped to its English source string.

    This inventory is the contract for ``spec/i18n/<locale>.json``: a catalogue
    must cover exactly these keys - no more, no fewer.
    """
    keys: dict[str, str] = {}

    for entry in spec.wording["strings"]:
        keys[f"wording.{entry['key']}"] = entry["en"]

    for role in spec.roles["roles"]:
        keys[f"role.{role['key']}.label"] = role["label"]

    for domain in spec.domain_list:
        for attr in ("label", "report_label", "short_label"):
            keys[f"domain.{domain['key']}.{attr}"] = domain[attr]

    for scale in spec.scales["scales"]:
        keys[f"scale.{scale['key']}.label"] = scale["label"]
        for value in scale["values"]:
            keys[f"scale.{scale['key']}.{value['key']}.label"] = value["label"]
            if "short_label" in value:
                keys[f"scale.{scale['key']}.{value['key']}.short_label"] = value["short_label"]

    for group in spec.groups["groups"]:
        keys[f"group.{group['key']}.label"] = group["label"]
        keys[f"group.{group['key']}.short_label"] = group["short_label"]

    for timepoint in spec.timepoints["timepoints"]:
        keys[f"timepoint.{timepoint['key']}.label"] = timepoint["label"]

    for flag in spec.flag_list:
        keys[f"capability_flag.{flag['key']}.label"] = flag["label"]
        keys[f"capability_flag.{flag['key']}.slp_question"] = flag["slp_question"]
        if "masked_reason" in flag:
            keys[f"capability_flag.{flag['key']}.masked_reason"] = flag["masked_reason"]

    for variable in spec.clinical_variables["variables"]:
        keys[f"clinical_variable.{variable['key']}.label"] = variable["label"]
        for value in variable.get("values", []):
            keys[f"clinical_variable.{variable['key']}.{value['key']}.label"] = value["label"]

    for enum in spec.status_enums:
        for value in enum["values"]:
            keys[f"status.{enum['key']}.{value['key']}.label"] = value["label"]
        derived = enum.get("derived_chip")
        if derived is not None:
            keys[f"status.{enum['key']}.{derived['key']}.label"] = derived["label"]

    for activity in spec.activity_list:
        akey = activity["key"]
        for attr in ("title", "short_title", "approx_duration_label"):
            keys[f"activity.{akey}.{attr}"] = activity[attr]
        for index, line in enumerate(activity["parent_instructions"]):
            keys[f"activity.{akey}.parent_instructions.{index}"] = line
        for index, line in enumerate(activity["parent_warnings"]):
            keys[f"activity.{akey}.parent_warnings.{index}"] = line
        for part in activity["parts"]:
            keys[f"activity.{akey}.parts.{part['key']}.label"] = part["label"]

    for group in spec.qc_groups:
        keys[f"qc.{group['key']}.label"] = group["label"]
        for dimension in group["dimensions"]:
            keys[f"qc.{group['key']}.{dimension['key']}.label"] = dimension["label"]
            keys[f"qc.{group['key']}.{dimension['key']}.parent_hint"] = dimension["parent_hint"]

    for outcome in spec.qc["policy"]["outcomes"]:
        keys[f"qc.outcome.{outcome['key']}.label"] = outcome["label"]

    return keys


def validate(spec: Spec) -> None:
    """Check every structural and clinical invariant of the specification.

    Raises:
        SpecError: listing every problem found.
    """
    problems: list[str] = []

    def require(condition: bool, message: str) -> None:
        if not condition:
            problems.append(message)

    # --- verbatim clinical wording (2.6, 2.9, 2.10, 2.11) ---------------------
    wording = {entry["key"]: entry["en"] for entry in spec.wording["strings"]}
    for key, expected in REQUIRED_WORDING.items():
        require(key in wording, f"wording.json is missing the required string {key!r}")
        if key in wording:
            require(
                wording[key] == expected,
                f"wording.{key} must be exactly {expected!r}, found {wording[key]!r}",
            )

    # --- domains (2.1) --------------------------------------------------------
    domain_keys = tuple(d["key"] for d in spec.domain_list)
    require(
        domain_keys == REQUIRED_DOMAIN_KEYS,
        f"domains must be exactly {REQUIRED_DOMAIN_KEYS} in that order, found {domain_keys}",
    )
    numbers = [d["number"] for d in spec.domain_list]
    require(numbers == [1, 2, 3, 4, 5, 6], f"domain numbers must be 1..6 in order, found {numbers}")

    # --- scales (2.2, 2.3) ----------------------------------------------------
    scale_keys = {s["key"] for s in spec.scales["scales"]}
    for required_scale in ("domain_rating", "overall_level"):
        require(required_scale in scale_keys, f"scales.json is missing {required_scale!r}")
    if "domain_rating" in scale_keys:
        rating = spec.scale("domain_rating")
        values = [v["value"] for v in rating["values"]]
        require(values == [0, 1, 2, 3], f"domain_rating values must be 0..3, found {values}")
        require(rating["min"] == 0 and rating["max"] == 3, "domain_rating bounds must be 0 and 3")
    if "overall_level" in scale_keys:
        level = spec.scale("overall_level")
        values = [v["value"] for v in level["values"]]
        require(values == [1, 2, 3, 4, 5], f"overall_level values must be 1..5, found {values}")
        require(level["min"] == 1 and level["max"] == 5, "overall_level bounds must be 1 and 5")
        require(
            level.get("not_an_average") is True,
            "overall_level must record not_an_average=true (build spec 2.3)",
        )

    # --- groups (2.4) and timepoints (2.7) ------------------------------------
    group_keys = tuple(g["key"] for g in spec.groups["groups"])
    require(group_keys == ("g1", "g2", "g3"), f"groups must be g1, g2, g3, found {group_keys}")
    timepoint_keys = tuple(t["key"] for t in spec.timepoints["timepoints"])
    require(
        timepoint_keys == REQUIRED_TIMEPOINTS,
        f"timepoints must be {REQUIRED_TIMEPOINTS}, found {timepoint_keys}",
    )
    horizons = tuple(spec.timepoints["prediction_horizons"])
    require(
        horizons == ("m6", "m12"),
        f"prediction horizons must be m6 and m12, found {horizons}",
    )

    # --- capability flags (2.6) ----------------------------------------------
    flag_keys = tuple(f["key"] for f in spec.flag_list)
    require(
        flag_keys == REQUIRED_CAPABILITY_FLAGS,
        f"capability flags must be exactly {REQUIRED_CAPABILITY_FLAGS}, found {flag_keys}",
    )
    for flag in spec.flag_list:
        polarity, masks_when, role = flag["polarity"], flag["masks_when"], flag["role"]
        if role == "context":
            require(
                masks_when is None,
                f"context flag {flag['key']} must have masks_when=null - it may never mask",
            )
        elif polarity == "ability":
            require(masks_when is False, f"ability flag {flag['key']} must mask when false")
        elif polarity == "restriction":
            require(masks_when is True, f"restriction flag {flag['key']} must mask when true")
        else:
            problems.append(f"flag {flag['key']} has unknown polarity {polarity!r}")

    tag_keys = {t["key"] for t in spec.capability_tags}
    for tag in spec.capability_tags:
        for condition in tag["conditions"]:
            require(
                condition["flag"] in set(flag_keys),
                f"capability tag {tag['key']} references unknown flag {condition['flag']!r}",
            )

    # --- clinical variables (2.5) --------------------------------------------
    variable_keys = tuple(v["key"] for v in spec.clinical_variables["variables"])
    require(
        variable_keys == REQUIRED_CLINICAL_VARIABLES,
        f"clinical variables must be exactly {REQUIRED_CLINICAL_VARIABLES}, found {variable_keys}",
    )
    for variable in spec.clinical_variables["variables"]:
        require(
            variable["required"] is True,
            f"clinical variable {variable['key']} must be required (build spec 2.5)",
        )
        if variable["type"] in {"enum", "enum_multi"} and "enum_source" not in variable:
            require(
                bool(variable.get("values")),
                f"clinical variable {variable['key']} is an enum but declares no values",
            )
        for flag_key in variable.get("informs_flags", []):
            require(
                flag_key in set(flag_keys),
                f"clinical variable {variable['key']} informs unknown flag {flag_key!r}",
            )

    # --- activities (2.8) -----------------------------------------------------
    activity_keys = tuple(a["key"] for a in spec.activity_list)
    require(
        activity_keys == REQUIRED_ACTIVITY_KEYS,
        f"activities must be exactly {REQUIRED_ACTIVITY_KEYS}, found {activity_keys}",
    )
    part_keys: set[str] = set()
    for activity in spec.activity_list:
        require(
            activity["min_duration_s"]
            <= activity["target_duration_s"]
            <= activity["max_duration_s"],
            f"activity {activity['key']} has an inconsistent duration window",
        )
        for domain_key in activity["primary_domains"] + activity.get("secondary_domains", []):
            require(
                domain_key in set(domain_keys),
                f"activity {activity['key']} references unknown domain {domain_key!r}",
            )
        for part in activity["parts"]:
            require(part["key"] not in part_keys, f"duplicate activity part {part['key']!r}")
            part_keys.add(part["key"])
        require(
            bool(activity["parent_instructions"]),
            f"activity {activity['key']} has no parent instructions",
        )

    # --- QC (2.9) -------------------------------------------------------------
    seen_failure_codes: set[str] = set()
    for group in spec.qc_groups:
        for dimension in group["dimensions"]:
            code = dimension["failure_code"]
            require(code not in seen_failure_codes, f"duplicate QC failure code {code!r}")
            seen_failure_codes.add(code)
            require(
                dimension["severity"] in {"blocking", "warning"},
                f"QC dimension {dimension['key']} has unknown severity {dimension['severity']!r}",
            )
    qc_group_keys = tuple(g["key"] for g in spec.qc_groups)
    require(
        qc_group_keys == ("video", "child", "environment", "audio"),
        f"QC groups must be video, child, environment, audio - found {qc_group_keys}",
    )
    require(
        spec.qc["policy"]["on_failure"]["message_wording_key"] in wording,
        "QC failure must reference a declared wording key for its parent message",
    )

    # --- statuses -------------------------------------------------------------
    for enum in spec.status_enums:
        status_values = {v["key"] for v in enum["values"]}
        require(
            len(status_values) == len(enum["values"]),
            f"status enum {enum['key']} has duplicate keys",
        )
        for transition in enum.get("transitions", []):
            require(
                transition["from"] in status_values,
                f"{enum['key']} transition from unknown status {transition['from']!r}",
            )
            for target in transition["to"]:
                require(
                    target in status_values,
                    f"{enum['key']} transition to unknown status {target!r}",
                )
        for value in enum["values"]:
            wording_key = value.get("body_wording_key")
            if wording_key is not None:
                require(
                    wording_key in wording,
                    f"{enum['key']}.{value['key']} references unknown wording {wording_key!r}",
                )

    # --- features (2.8, feature schema v1) ------------------------------------
    kind_keys = {k["key"] for k in spec.features["kinds"]}
    seen_feature_keys: set[str] = set()
    covered_domains: set[str] = set()
    covered_activities: set[str] = set()
    for feature in spec.feature_list:
        key = feature["key"]
        require(key not in seen_feature_keys, f"duplicate feature key {key!r}")
        seen_feature_keys.add(key)
        require(feature["kind"] in kind_keys, f"feature {key} has unknown kind {feature['kind']!r}")
        require(
            feature["activity"] in set(activity_keys) | {"any"},
            f"feature {key} has unknown activity {feature['activity']!r}",
        )
        require(
            feature["part"] in part_keys | {"session"},
            f"feature {key} has unknown part {feature['part']!r}",
        )
        for domain_key in feature["domains"]:
            require(domain_key in set(domain_keys), f"feature {key} references unknown domain")
            covered_domains.add(domain_key)
        for tag in feature["requires"]:
            require(tag in tag_keys, f"feature {key} requires unknown capability tag {tag!r}")
        if feature["kind"] == "ordinal":
            require(
                feature.get("scale") in scale_keys,
                f"ordinal feature {key} must name a declared scale",
            )
        low, high = feature["mock"]
        require(low <= high, f"feature {key} has an inverted mock range")
        covered_activities.add(feature["activity"])

    for domain_key in domain_keys:
        require(domain_key in covered_domains, f"no feature contributes to domain {domain_key!r}")
    for activity_key in activity_keys:
        require(
            activity_key in covered_activities, f"no feature is extracted from {activity_key!r}"
        )

    require(
        spec.features["schema_version"] == spec.meta["feature_schema_version"],
        "features_v1.json schema_version must match meta.json feature_schema_version",
    )

    # --- translation coverage -------------------------------------------------
    if not problems:
        inventory = set(translatable_keys(spec))
        for locale, messages in spec.translations.items():
            missing = sorted(inventory - set(messages))
            extra = sorted(set(messages) - inventory)
            require(not missing, f"locale {locale} is missing {len(missing)} keys: {missing[:8]}")
            require(not extra, f"locale {locale} has {len(extra)} unknown keys: {extra[:8]}")
            blank = sorted(k for k, v in messages.items() if not v.strip())
            require(not blank, f"locale {locale} has blank translations: {blank[:8]}")

    if problems:
        raise SpecError(
            "the clinical specification is inconsistent:\n  - " + "\n  - ".join(problems)
        )
