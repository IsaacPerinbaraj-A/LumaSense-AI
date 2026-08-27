"""Emit the TypeScript mirror of the clinical specification.

Output: ``shared/typescript/src/generated/constants.ts``.

The TypeScript surface is consumed by the Next.js SLP application. It emits
``as const`` tuples plus derived union types, so that a domain key, a status or a
capability tag is checked at compile time rather than passed around as ``string``.
"""

from __future__ import annotations

from .loader import Spec
from .render import banner, pascal, screaming, ts_str, ts_value

GENERATOR = "shared/codegen/emit_typescript.py"


def _union(name: str, keys: list[str], doc: str) -> list[str]:
    base = name[:-3] if name.endswith("Key") else name
    const_name = f"{screaming(base)}_KEYS"
    return [
        f"/** {doc} */",
        f"export const {const_name} = [{', '.join(ts_str(k) for k in keys)}] as const;",
        f"export type {name} = (typeof {const_name})[number];",
        "",
    ]


def _interface(name: str, fields: list[tuple[str, str]], doc: str) -> list[str]:
    lines = [f"/** {doc} */", f"export interface {name} {{"]
    lines.extend(f"  readonly {field}: {type_};" for field, type_ in fields)
    lines.extend(["}", ""])
    return lines


def _record(
    name: str, key_type: str, value_type: str, rows: list[tuple[str, str]], doc: str
) -> list[str]:
    lines = [
        f"/** {doc} */",
        f"export const {name}: Readonly<Record<{key_type}, {value_type}>> = {{",
    ]
    for key_expr, value_expr in rows:
        lines.append(f"  [{key_expr}]: {value_expr},")
    lines.extend(["} as const;", ""])
    return lines


def _obj(pairs: list[tuple[str, str]]) -> str:
    return "{ " + ", ".join(f"{k}: {v}" for k, v in pairs) + " }"


def emit(spec: Spec) -> str:
    """Render the generated TypeScript constants module."""
    out: list[str] = []
    out.extend(banner("//", spec.digest, GENERATOR))
    out.append("")

    meta = spec.meta
    out.append("// --- system metadata -------------------------------------------------------")
    out.append("")
    for name, key in (
        ("PRODUCT_NAME", "product_name"),
        ("PROTOCOL_SYSTEM_NAME", "protocol_system_name"),
        ("INSTITUTION", "institution"),
        ("SPEC_VERSION", "spec_version"),
        ("FEATURE_SCHEMA_VERSION", "feature_schema_version"),
        ("REPORT_TITLE", "report_title"),
        ("PARTICIPANT_CODE_PREFIX_DEFAULT", "participant_code_prefix_default"),
        ("PARTICIPANT_CODE_PATTERN", "participant_code_pattern"),
        ("DEFAULT_LOCALE", "default_locale"),
    ):
        out.append(f"export const {name} = {ts_str(meta[key])};")
    out.append(f"export const SPEC_DIGEST = {ts_str(spec.digest)};")
    out.append(f"export const LOCALES = {ts_value(meta['locales'])} as const;")
    out.append("export type Locale = (typeof LOCALES)[number];")
    out.append("")

    out.append("// --- verbatim clinical wording (build spec 2.6, 2.9, 2.10, 2.11) -----------")
    out.append("//")
    out.append("// Contractual strings. Rendered character-for-character on every AI output")
    out.append("// screen, in every report and in every generated PDF.")
    out.append("")
    for entry in spec.wording["strings"]:
        out.append(f"export const {screaming(entry['key'])} = {ts_str(entry['en'])};")
    out.append("")

    out.append("// --- key unions ------------------------------------------------------------")
    out.append("")
    out.extend(
        _union("Role", [r["key"] for r in spec.roles["roles"]], "Role-based access control roles.")
    )
    out.extend(
        _union(
            "DomainKey",
            [d["key"] for d in spec.domain_list],
            "The six communication domains, in canonical order (build spec 2.1).",
        )
    )
    out.extend(
        _union(
            "ParticipantGroupKey",
            [g["key"] for g in spec.groups["groups"]],
            "Participant groups (build spec 2.4).",
        )
    )
    out.extend(
        _union(
            "TimepointKey",
            [t["key"] for t in spec.timepoints["timepoints"]],
            "Assessment timepoints (build spec 2.7).",
        )
    )
    out.extend(
        _union(
            "PredictionHorizon",
            list(spec.timepoints["prediction_horizons"]),
            "Prognostic horizons.",
        )
    )
    out.extend(
        _union(
            "CapabilityFlagKey",
            [f["key"] for f in spec.flag_list],
            "Motor and sensory safeguard flags (build spec 2.6).",
        )
    )
    out.extend(
        _union(
            "CapabilityTagKey",
            [t["key"] for t in spec.capability_tags],
            "Named capability requirements a feature may declare.",
        )
    )
    out.extend(
        _union(
            "ActivityKey",
            [a["key"] for a in spec.activity_list],
            "The five protocol activities (build spec 2.8).",
        )
    )
    part_keys = [p["key"] for a in spec.activity_list for p in a["parts"]] + ["session"]
    out.extend(_union("ActivityPartKey", part_keys, "Activity parts, plus session-level metadata."))

    for enum in spec.status_enums:
        out.extend(
            _union(
                pascal(enum["key"]),
                [v["key"] for v in enum["values"]],
                f"{enum['label']}.",
            )
        )

    for variable in spec.clinical_variables["variables"]:
        if variable["type"] not in {"enum", "enum_multi"} or "enum_source" in variable:
            continue
        out.extend(
            _union(
                pascal(variable["key"]),
                [v["key"] for v in variable["values"]],
                f"{variable['label']} (build spec 2.5).",
            )
        )

    out.extend(
        _union(
            "QcDimensionGroupKey",
            [g["key"] for g in spec.qc_groups],
            "Automatic video QC dimension groups (build spec 2.9).",
        )
    )
    qc_dimensions = [(g, d) for g in spec.qc_groups for d in g["dimensions"]]
    out.extend(
        _union(
            "QcDimensionKey",
            [d["key"] for _, d in qc_dimensions],
            "Every automatic video QC dimension.",
        )
    )
    out.extend(
        _union(
            "QcFailureCode",
            [d["failure_code"] for _, d in qc_dimensions],
            "Machine-readable QC failure reasons.",
        )
    )
    out.extend(
        _union(
            "QcOutcome",
            [o["key"] for o in spec.qc["policy"]["outcomes"]],
            "Outcome of a single QC dimension.",
        )
    )
    out.extend(
        _union("QcSeverity", ["blocking", "warning"], "Whether a QC failure blocks analysis.")
    )
    out.extend(
        _union(
            "FeatureKind", [k["key"] for k in spec.features["kinds"]], "Feature measurement kind."
        )
    )
    out.extend(_union("AnalysisMode", list(meta["modes"]), "Global mock/real switch."))

    # numeric scales
    out.append("// --- rating scales (build spec 2.2, 2.3) -----------------------------------")
    out.append("")
    for scale in spec.scales["scales"]:
        numeric = all("value" in v for v in scale["values"])
        name = pascal(scale["key"])
        if numeric:
            numeric_values = [v["value"] for v in scale["values"]]
            out.append(f"/** {scale['label']} (build spec {scale['spec_ref']}). */")
            out.append(
                f"export const {screaming(scale['key'])}_VALUES = "
                f"[{', '.join(str(v) for v in numeric_values)}] as const;"
            )
            out.append(f"export type {name} = (typeof {screaming(scale['key'])}_VALUES)[number];")
            out.append("")
        else:
            out.extend(_union(name, [v["key"] for v in scale["values"]], f"{scale['label']}."))

    out.append("// --- record types ----------------------------------------------------------")
    out.append("")
    out.extend(
        _interface(
            "DomainInfo",
            [
                ("number", "number"),
                ("key", "DomainKey"),
                ("label", "string"),
                ("reportLabel", "string"),
                ("shortLabel", "string"),
                ("colorToken", "string"),
                ("description", "string"),
                ("includes", "readonly string[]"),
                ("primaryActivities", "readonly ActivityKey[]"),
                ("contributingActivities", "readonly ActivityKey[]"),
            ],
            "One communication domain and its clinical metadata.",
        )
    )
    out.extend(
        _interface(
            "GroupInfo",
            [
                ("key", "ParticipantGroupKey"),
                ("code", "string"),
                ("label", "string"),
                ("shortLabel", "string"),
                ("order", "number"),
                ("clinicalNote", "string"),
            ],
            "One participant group.",
        )
    )
    out.extend(
        _interface(
            "TimepointInfo",
            [
                ("key", "TimepointKey"),
                ("label", "string"),
                ("order", "number"),
                ("offsetMonths", "number"),
                ("isGroundTruthSource", "boolean"),
                ("description", "string"),
            ],
            "One assessment timepoint.",
        )
    )
    out.extend(
        _interface(
            "CapabilityFlagInfo",
            [
                ("key", "CapabilityFlagKey"),
                ("order", "number"),
                ("label", "string"),
                ("slpQuestion", "string"),
                ("role", "'mask' | 'context'"),
                ("polarity", "'ability' | 'restriction' | 'context'"),
                ("masksWhen", "boolean | null"),
                ("maskedReason", "string | null"),
                ("defaultValue", "boolean"),
                ("uiNote", "string"),
            ],
            "One motor or sensory safeguard flag.",
        )
    )
    out.extend(
        _interface(
            "CapabilityTagInfo",
            [
                ("key", "CapabilityTagKey"),
                ("label", "string"),
                (
                    "conditions",
                    "readonly { readonly flag: CapabilityFlagKey; readonly mustBe: boolean }[]",
                ),
            ],
            "A named capability requirement, satisfied only when every condition holds.",
        )
    )
    out.extend(
        _interface(
            "ActivityPartInfo",
            [("key", "ActivityPartKey"), ("label", "string"), ("description", "string")],
            "One part of a protocol activity.",
        )
    )
    out.extend(
        _interface(
            "ActivityInfo",
            [
                ("number", "number"),
                ("key", "ActivityKey"),
                ("title", "string"),
                ("shortTitle", "string"),
                ("approxDurationLabel", "string"),
                ("targetDurationS", "number"),
                ("minDurationS", "number"),
                ("maxDurationS", "number"),
                ("purpose", "readonly string[]"),
                ("parentInstructions", "readonly string[]"),
                ("parentWarnings", "readonly string[]"),
                ("parts", "readonly ActivityPartInfo[]"),
                ("primaryDomains", "readonly DomainKey[]"),
                ("secondaryDomains", "readonly DomainKey[]"),
                ("handsVisibleRequired", "boolean"),
                ("audioRequired", "boolean"),
            ],
            "One activity of the five-activity video protocol.",
        )
    )
    out.extend(
        _interface(
            "ScaleValueInfo",
            [
                ("key", "string"),
                ("label", "string"),
                ("shortLabel", "string | null"),
                ("value", "number | null"),
                ("colorToken", "string"),
                ("minProbability", "number | null"),
                ("maxProbability", "number | null"),
            ],
            "One point on a rating scale, or one band of a banded scale.",
        )
    )
    out.extend(
        _interface(
            "ScaleInfo",
            [
                ("key", "string"),
                ("label", "string"),
                ("kind", "string"),
                ("minimum", "number | null"),
                ("maximum", "number | null"),
                ("provisional", "boolean"),
                ("values", "readonly ScaleValueInfo[]"),
            ],
            "One rating scale.",
        )
    )
    out.extend(
        _interface(
            "EnumValueInfo",
            [
                ("key", "string"),
                ("label", "string"),
                ("order", "number"),
                ("isUnknown", "boolean"),
            ],
            "One permitted value of a clinical variable.",
        )
    )
    out.extend(
        _interface(
            "ClinicalVariableInfo",
            [
                ("order", "number"),
                ("key", "string"),
                ("label", "string"),
                ("type", "'integer' | 'enum' | 'enum_multi'"),
                ("required", "boolean"),
                ("provisional", "boolean"),
                ("enumSource", "string | null"),
                ("values", "readonly EnumValueInfo[]"),
                ("informsFlags", "readonly CapabilityFlagKey[]"),
            ],
            "One of the nine baseline clinical variables.",
        )
    )
    out.extend(
        _interface(
            "QcDimensionInfo",
            [
                ("key", "QcDimensionKey"),
                ("group", "QcDimensionGroupKey"),
                ("label", "string"),
                ("severity", "QcSeverity"),
                ("failureCode", "QcFailureCode"),
                ("failureReason", "string"),
                ("parentHint", "string"),
                ("measure", "string"),
                ("appliesWhen", "string | null"),
            ],
            "One automatic video QC dimension.",
        )
    )
    out.extend(
        _interface(
            "FeatureInfo",
            [
                ("key", "string"),
                ("label", "string"),
                ("activity", "string"),
                ("part", "ActivityPartKey"),
                ("kind", "FeatureKind"),
                ("domains", "readonly DomainKey[]"),
                ("requires", "readonly CapabilityTagKey[]"),
                ("protocolFeature", "string"),
                ("scale", "string | null"),
                ("mockMin", "number"),
                ("mockMax", "number"),
            ],
            "One declared behavioural feature of schema v1.",
        )
    )

    out.append("// --- tables ----------------------------------------------------------------")
    out.append("")

    rows = [
        (
            ts_str(d["key"]),
            _obj(
                [
                    ("number", str(d["number"])),
                    ("key", ts_str(d["key"])),
                    ("label", ts_str(d["label"])),
                    ("reportLabel", ts_str(d["report_label"])),
                    ("shortLabel", ts_str(d["short_label"])),
                    ("colorToken", ts_str(d["color_token"])),
                    ("description", ts_str(d["description"])),
                    ("includes", ts_value(d["includes"])),
                    ("primaryActivities", ts_value(d["primary_activities"])),
                    ("contributingActivities", ts_value(d["contributing_activities"])),
                ]
            ),
        )
        for d in spec.domain_list
    ]
    out.extend(
        _record(
            "DOMAINS",
            "DomainKey",
            "DomainInfo",
            rows,
            "The six domains. DOMAIN_KEY_KEYS holds the canonical display order.",
        )
    )

    rows = [
        (
            ts_str(g["key"]),
            _obj(
                [
                    ("key", ts_str(g["key"])),
                    ("code", ts_str(g["code"])),
                    ("label", ts_str(g["label"])),
                    ("shortLabel", ts_str(g["short_label"])),
                    ("order", str(g["order"])),
                    ("clinicalNote", ts_str(g["clinical_note"])),
                ]
            ),
        )
        for g in spec.groups["groups"]
    ]
    out.extend(_record("GROUPS", "ParticipantGroupKey", "GroupInfo", rows, "Participant groups."))

    rows = [
        (
            ts_str(t["key"]),
            _obj(
                [
                    ("key", ts_str(t["key"])),
                    ("label", ts_str(t["label"])),
                    ("order", str(t["order"])),
                    ("offsetMonths", str(t["offset_months"])),
                    ("isGroundTruthSource", ts_value(t["is_ground_truth_source"])),
                    ("description", ts_str(t["description"])),
                ]
            ),
        )
        for t in spec.timepoints["timepoints"]
    ]
    out.extend(
        _record("TIMEPOINTS", "TimepointKey", "TimepointInfo", rows, "Assessment timepoints.")
    )
    out.append(f"export const FOLLOWUP_WINDOW_DAYS = {spec.timepoints['followup_window_days']};")
    out.append(
        "export const FOLLOWUP_OVERDUE_AFTER_DAYS = "
        f"{spec.timepoints['followup_overdue_after_days']};"
    )
    out.append("")

    rows = [
        (
            ts_str(f["key"]),
            _obj(
                [
                    ("key", ts_str(f["key"])),
                    ("order", str(f["order"])),
                    ("label", ts_str(f["label"])),
                    ("slpQuestion", ts_str(f["slp_question"])),
                    ("role", ts_str(f["role"])),
                    ("polarity", ts_str(f["polarity"])),
                    ("masksWhen", ts_value(f["masks_when"])),
                    ("maskedReason", ts_value(f.get("masked_reason"))),
                    ("defaultValue", ts_value(f["default"])),
                    ("uiNote", ts_str(f["ui_note"])),
                ]
            ),
        )
        for f in spec.flag_list
    ]
    out.extend(
        _record(
            "CAPABILITY_FLAGS",
            "CapabilityFlagKey",
            "CapabilityFlagInfo",
            rows,
            "The six capability flags (build spec 2.6).",
        )
    )

    rows = [
        (
            ts_str(t["key"]),
            _obj(
                [
                    ("key", ts_str(t["key"])),
                    ("label", ts_str(t["label"])),
                    (
                        "conditions",
                        "["
                        + ", ".join(
                            _obj([("flag", ts_str(c["flag"])), ("mustBe", ts_value(c["must_be"]))])
                            for c in t["conditions"]
                        )
                        + "]",
                    ),
                ]
            ),
        )
        for t in spec.capability_tags
    ]
    out.extend(
        _record(
            "CAPABILITY_TAGS",
            "CapabilityTagKey",
            "CapabilityTagInfo",
            rows,
            "Capability requirements referenced by behavioural features.",
        )
    )

    rows = []
    for a in spec.activity_list:
        parts = (
            "["
            + ", ".join(
                _obj(
                    [
                        ("key", ts_str(p["key"])),
                        ("label", ts_str(p["label"])),
                        ("description", ts_str(p["description"])),
                    ]
                )
                for p in a["parts"]
            )
            + "]"
        )
        rows.append(
            (
                ts_str(a["key"]),
                _obj(
                    [
                        ("number", str(a["number"])),
                        ("key", ts_str(a["key"])),
                        ("title", ts_str(a["title"])),
                        ("shortTitle", ts_str(a["short_title"])),
                        ("approxDurationLabel", ts_str(a["approx_duration_label"])),
                        ("targetDurationS", str(a["target_duration_s"])),
                        ("minDurationS", str(a["min_duration_s"])),
                        ("maxDurationS", str(a["max_duration_s"])),
                        ("purpose", ts_value(a["purpose"])),
                        ("parentInstructions", ts_value(a["parent_instructions"])),
                        ("parentWarnings", ts_value(a["parent_warnings"])),
                        ("parts", parts),
                        ("primaryDomains", ts_value(a["primary_domains"])),
                        ("secondaryDomains", ts_value(a.get("secondary_domains", []))),
                        ("handsVisibleRequired", ts_value(a["hands_visible_required"])),
                        ("audioRequired", ts_value(a["audio_required"])),
                    ]
                ),
            )
        )
    out.extend(
        _record(
            "ACTIVITIES",
            "ActivityKey",
            "ActivityInfo",
            rows,
            "The five-activity video protocol (build spec 2.8).",
        )
    )

    recording = spec.activities["recording_spec"]
    out.append("// --- recording specification (build spec 2.8) ------------------------------")
    out.append("//")
    out.append("// The same numbers the mobile camera screen enforces. The browser recorder in")
    out.append("// the web app checks against these before upload, so a parent recording from a")
    out.append("// laptop is held to the protocol rather than to whatever the webcam defaulted to.")
    out.append("")
    out.append(f"export const RECORDING_ORIENTATION = {ts_str(recording['orientation'])};")
    out.append(f"export const RECORDING_MIN_HEIGHT_PX = {recording['min_height_px']};")
    out.append(f"export const RECORDING_TARGET_FPS = {recording['target_fps']};")
    out.append(f"export const RECORDING_FPS_TOLERANCE = {recording['fps_tolerance']};")
    out.append("")
    out.append("/** What every recording must show, in the order the parent is told. */")
    out.append(
        f"export const RECORDING_MUST_CAPTURE = {ts_value(recording['must_capture'])} as const;"
    )
    out.append("")
    out.append("/** What the recording environment must be like. */")
    out.append(
        f"export const RECORDING_ENVIRONMENT = {ts_value(recording['environment'])} as const;"
    )
    out.append("")

    rows = []
    for s in spec.scales["scales"]:
        values_expr = (
            "["
            + ", ".join(
                _obj(
                    [
                        ("key", ts_str(v["key"])),
                        ("label", ts_str(v["label"])),
                        ("shortLabel", ts_value(v.get("short_label"))),
                        ("value", ts_value(v.get("value"))),
                        ("colorToken", ts_str(v["color_token"])),
                        ("minProbability", ts_value(v.get("min_probability"))),
                        ("maxProbability", ts_value(v.get("max_probability"))),
                    ]
                )
                for v in s["values"]
            )
            + "]"
        )
        rows.append(
            (
                ts_str(s["key"]),
                _obj(
                    [
                        ("key", ts_str(s["key"])),
                        ("label", ts_str(s["label"])),
                        ("kind", ts_str(s["kind"])),
                        ("minimum", ts_value(s.get("min"))),
                        ("maximum", ts_value(s.get("max"))),
                        ("provisional", ts_value(s["provisional"])),
                        ("values", values_expr),
                    ]
                ),
            )
        )
    out.extend(_record("SCALES", "string", "ScaleInfo", rows, "Every rating scale."))

    rows = []
    for v in spec.clinical_variables["variables"]:
        values_expr = (
            "["
            + ", ".join(
                _obj(
                    [
                        ("key", ts_str(item["key"])),
                        ("label", ts_str(item["label"])),
                        ("order", str(item["order"])),
                        ("isUnknown", ts_value(item.get("is_unknown", False))),
                    ]
                )
                for item in v.get("values", [])
            )
            + "]"
        )
        rows.append(
            (
                ts_str(v["key"]),
                _obj(
                    [
                        ("order", str(v["order"])),
                        ("key", ts_str(v["key"])),
                        ("label", ts_str(v["label"])),
                        ("type", ts_str(v["type"])),
                        ("required", ts_value(v["required"])),
                        ("provisional", ts_value(v["provisional"])),
                        ("enumSource", ts_value(v.get("enum_source"))),
                        ("values", values_expr),
                        ("informsFlags", ts_value(v.get("informs_flags", []))),
                    ]
                ),
            )
        )
    out.extend(
        _record(
            "CLINICAL_VARIABLES",
            "string",
            "ClinicalVariableInfo",
            rows,
            "The nine required baseline clinical variables (build spec 2.5), in form order.",
        )
    )

    rows = []
    for group in spec.qc_groups:
        for d in group["dimensions"]:
            rows.append(
                (
                    ts_str(d["key"]),
                    _obj(
                        [
                            ("key", ts_str(d["key"])),
                            ("group", ts_str(group["key"])),
                            ("label", ts_str(d["label"])),
                            ("severity", ts_str(d["severity"])),
                            ("failureCode", ts_str(d["failure_code"])),
                            ("failureReason", ts_str(d["failure_reason"])),
                            ("parentHint", ts_str(d["parent_hint"])),
                            ("measure", ts_str(d["measure"])),
                            ("appliesWhen", ts_value(d.get("applies_when"))),
                        ]
                    ),
                )
            )
    out.extend(
        _record(
            "QC_DIMENSIONS",
            "QcDimensionKey",
            "QcDimensionInfo",
            rows,
            "Every automatic QC dimension (build spec 2.9). All of them are stored and displayed.",
        )
    )

    # Two flat lookups over the same dimensions. A pre-upload check knows only the
    # dimension it approximates, and needs the parent's hint and the severity
    # without walking the group structure of QC_DIMENSIONS.
    rows = [
        (ts_str(d["key"]), ts_str(f"qc.{group['key']}.{d['key']}.parent_hint"))
        for group in spec.qc_groups
        for d in group["dimensions"]
    ]
    out.extend(
        _record(
            "QC_PARENT_HINT_KEYS",
            "QcDimensionKey",
            "string",
            rows,
            "Localisation key for a QC dimension's parent-facing hint.",
        )
    )

    rows = [
        (ts_str(d["key"]), ts_value(d["severity"] == "blocking"))
        for group in spec.qc_groups
        for d in group["dimensions"]
    ]
    out.extend(
        _record(
            "QC_DIMENSION_IS_BLOCKING",
            "QcDimensionKey",
            "boolean",
            rows,
            "Whether a failing QC dimension blocks analysis and forces a re-record.",
        )
    )

    rows = []
    for f in spec.feature_list:
        low, high = f["mock"]
        rows.append(
            (
                ts_str(f["key"]),
                _obj(
                    [
                        ("key", ts_str(f["key"])),
                        ("label", ts_str(f["label"])),
                        ("activity", ts_str(f["activity"])),
                        ("part", ts_str(f["part"])),
                        ("kind", ts_str(f["kind"])),
                        ("domains", ts_value(f["domains"])),
                        ("requires", ts_value(f["requires"])),
                        ("protocolFeature", ts_str(f["protocol_feature"])),
                        ("scale", ts_value(f.get("scale"))),
                        ("mockMin", repr(float(low))),
                        ("mockMax", repr(float(high))),
                    ]
                ),
            )
        )
    out.extend(
        _record(
            "FEATURES",
            "string",
            "FeatureInfo",
            rows,
            "Behavioural feature schema v1: the contract between pipeline/, ml/ and the UI.",
        )
    )

    rows = []
    for enum in spec.status_enums:
        for value in enum["values"]:
            rows.append(
                (
                    ts_str(f"{enum['key']}.{value['key']}"),
                    ts_str(value.get("color_token", "status-neutral")),
                )
            )
        derived = enum.get("derived_chip")
        if derived is not None:
            rows.append((ts_str(f"{enum['key']}.{derived['key']}"), ts_str(derived["color_token"])))
    out.extend(
        _record(
            "STATUS_COLOR_TOKENS",
            "string",
            "string",
            rows,
            "Semantic colour token per status value, so status colouring is consistent everywhere.",
        )
    )

    out.append("/** Translatable message keys, mirrored from the spec i18n inventory. */")
    out.append("export type MessageKey = string;")
    out.append("")
    return "\n".join(out).rstrip() + "\n"
