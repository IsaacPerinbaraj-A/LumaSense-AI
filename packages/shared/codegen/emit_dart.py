"""Emit the Dart mirror of the clinical specification.

Output: ``packages/shared/dart/lib/src/generated/constants.dart``.

The Dart surface is consumed by the Flutter parent app. It is deliberately the
narrowest of the three: the parent app needs the activity protocol, the recording
specification, the QC hints and the verbatim wording, but never the ML feature
schema or the audit vocabulary. Enhanced enums carry their clinical metadata so a
screen can render an activity without restating a single string.
"""

from __future__ import annotations

from .loader import Spec
from .render import banner, dart_enum_member, dart_str, dart_value

GENERATOR = "packages/shared/codegen/emit_dart.py"


def _simple_enum(name: str, keys: list[str], doc: str) -> list[str]:
    lines = [f"/// {doc}", f"enum {name} {{"]
    for key in keys:
        lines.append(f"  {dart_enum_member(key)}({dart_str(key)}),")
    lines.extend(
        [
            "  ;",
            "",
            f"  const {name}(this.key);",
            "",
            "  /// The wire value used by the API and by the shared specification.",
            "  final String key;",
            "",
            f"  /// Parse a wire value, or throw if it is not a known {name}.",
            f"  static {name} fromKey(String value) =>",
            f"      {name}.values.firstWhere((item) => item.key == value);",
            "}",
            "",
        ]
    )
    return lines


def emit(spec: Spec) -> str:
    """Render the generated Dart constants library."""
    out: list[str] = []
    out.extend(banner("//", spec.digest, GENERATOR))
    out.append("")
    out.append("/// Clinical constants for the LumaSense AI parent app, generated from the")
    out.append("/// shared specification. Do not edit; edit packages/shared/spec/*.json.")
    out.append("library;")
    out.append("")

    meta = spec.meta
    out.append("// --- system metadata -------------------------------------------------------")
    out.append("")
    for name, key in (
        ("productName", "product_name"),
        ("specVersion", "spec_version"),
        ("featureSchemaVersion", "feature_schema_version"),
        ("participantCodePattern", "participant_code_pattern"),
        ("defaultLocale", "default_locale"),
    ):
        out.append(f"const String {name} = {dart_str(meta[key])};")
    out.append(f"const String specDigest = {dart_str(spec.digest)};")
    out.append("const List<String> supportedLocales = " + dart_value(meta["locales"]) + ";")
    out.append("")

    out.append("// --- verbatim clinical wording (build spec 2.6, 2.9, 2.10, 2.11) -----------")
    out.append("//")
    out.append("// Contractual strings. The parent app renders the re-record message exactly as")
    out.append("// written here, in the parent's chosen locale.")
    out.append("")
    for entry in spec.wording["strings"]:
        out.append(f"const String {_camel(entry['key'])} = {dart_str(entry['en'])};")
    out.append("")

    out.append("// --- enumerations ----------------------------------------------------------")
    out.append("")
    out.extend(
        _simple_enum("Role", [r["key"] for r in spec.roles["roles"]], "Role-based access roles.")
    )
    out.extend(
        _simple_enum(
            "ParticipantGroup",
            [g["key"] for g in spec.groups["groups"]],
            "Participant groups (build spec 2.4).",
        )
    )
    out.extend(
        _simple_enum(
            "VideoStatus",
            [
                v["key"]
                for e in spec.status_enums
                if e["key"] == "video_status"
                for v in e["values"]
            ],
            "Video processing status shown on the activity checklist.",
        )
    )
    out.extend(
        _simple_enum(
            "NotificationType",
            [
                v["key"]
                for e in spec.status_enums
                if e["key"] == "notification_type"
                for v in e["values"]
            ],
            "Push and in-app notification types.",
        )
    )
    out.extend(
        _simple_enum(
            "QcOutcome",
            [o["key"] for o in spec.qc["policy"]["outcomes"]],
            "Outcome of a single QC dimension.",
        )
    )
    out.extend(
        _simple_enum(
            "QcDimensionKey",
            [d["key"] for g in spec.qc_groups for d in g["dimensions"]],
            "Every automatic video QC dimension (build spec 2.9).",
        )
    )
    out.extend(
        _simple_enum(
            "DomainKey",
            [d["key"] for d in spec.domain_list],
            "The six communication domains, in canonical order (build spec 2.1).",
        )
    )

    # --- activity enum with clinical metadata --------------------------------
    out.append("/// The five-activity video protocol (build spec 2.8).")
    out.append("///")
    out.append("/// [minDurationS] and [maxDurationS] are enforced by the camera screen; the")
    out.append("/// recording is rejected on device before upload if it falls outside them.")
    out.append("enum Activity {")
    for a in spec.activity_list:
        akey = a["key"]
        out.append(f"  {dart_enum_member(akey)}(")
        out.append(f"    key: {dart_str(akey)},")
        out.append(f"    number: {a['number']},")
        out.append(f"    titleKey: {dart_str('activity.' + akey + '.title')},")
        out.append(f"    shortTitleKey: {dart_str('activity.' + akey + '.short_title')},")
        out.append(
            "    durationLabelKey: " + dart_str("activity." + akey + ".approx_duration_label") + ","
        )
        out.append(f"    targetDurationS: {a['target_duration_s']},")
        out.append(f"    minDurationS: {a['min_duration_s']},")
        out.append(f"    maxDurationS: {a['max_duration_s']},")
        out.append(f"    instructionCount: {len(a['parent_instructions'])},")
        out.append(f"    warningCount: {len(a['parent_warnings'])},")
        out.append(f"    handsVisibleRequired: {dart_value(a['hands_visible_required'])},")
        out.append(f"    audioRequired: {dart_value(a['audio_required'])},")
        out.append("  ),")
    out.extend(
        [
            "  ;",
            "",
            "  const Activity({",
            "    required this.key,",
            "    required this.number,",
            "    required this.titleKey,",
            "    required this.shortTitleKey,",
            "    required this.durationLabelKey,",
            "    required this.targetDurationS,",
            "    required this.minDurationS,",
            "    required this.maxDurationS,",
            "    required this.instructionCount,",
            "    required this.warningCount,",
            "    required this.handsVisibleRequired,",
            "    required this.audioRequired,",
            "  });",
            "",
            "  /// Wire value: the activity tag stored on every video.",
            "  final String key;",
            "",
            "  /// Position in the protocol, 1 to 5.",
            "  final int number;",
            "",
            "  /// Localisation key for the activity title.",
            "  final String titleKey;",
            "",
            "  /// Localisation key for the short title used on the checklist.",
            "  final String shortTitleKey;",
            "",
            "  /// Localisation key for the parent-facing approximate duration.",
            "  final String durationLabelKey;",
            "",
            "  /// Duration the on-screen timer counts toward, in seconds.",
            "  final int targetDurationS;",
            "",
            "  /// Shortest acceptable recording, in seconds. Enforced before upload.",
            "  final int minDurationS;",
            "",
            "  /// Longest acceptable recording, in seconds. Enforced before upload.",
            "  final int maxDurationS;",
            "",
            "  /// Number of localised instruction lines for this activity.",
            "  final int instructionCount;",
            "",
            "  /// Number of localised warning lines for this activity.",
            "  final int warningCount;",
            "",
            "  /// Whether the child's hands must be visible for this activity.",
            "  final bool handsVisibleRequired;",
            "",
            "  /// Whether a usable audio track is required for this activity.",
            "  final bool audioRequired;",
            "",
            "  /// Localisation keys for this activity's instruction lines, in order.",
            "  List<String> get instructionKeys => List<String>.generate(",
            "        instructionCount,",
            "        (index) => 'activity.$key.parent_instructions.$index',",
            "      );",
            "",
            "  /// Localisation keys for this activity's warning lines, in order.",
            "  List<String> get warningKeys => List<String>.generate(",
            "        warningCount,",
            "        (index) => 'activity.$key.parent_warnings.$index',",
            "      );",
            "",
            "  /// Parse a wire value, or throw if it is not a known activity.",
            "  static Activity fromKey(String value) =>",
            "      Activity.values.firstWhere((item) => item.key == value);",
            "}",
            "",
        ]
    )

    recording = spec.activities["recording_spec"]
    out.append("// --- recording specification (build spec 2.8) ------------------------------")
    out.append("//")
    out.append("// Enforced by the camera screen: the app locks orientation, requests the")
    out.append("// minimum height and target frame rate, and re-checks before upload.")
    out.append("")
    out.append(f"const String recordingOrientation = {dart_str(recording['orientation'])};")
    out.append(f"const int recordingMinHeightPx = {recording['min_height_px']};")
    out.append(f"const int recordingTargetFps = {recording['target_fps']};")
    out.append(f"const int recordingFpsTolerance = {recording['fps_tolerance']};")
    out.append("")

    out.append("// --- capability flags (build spec 2.6) -------------------------------------")
    out.append("")
    out.append("/// Motor and sensory safeguard flag keys, in canonical order.")
    out.append(
        "const List<String> capabilityFlagKeys = "
        + dart_value([f["key"] for f in spec.flag_list])
        + ";"
    )
    out.append("")

    out.append("// --- QC dimensions the parent app can explain ------------------------------")
    out.append("")
    out.append("/// Localisation key for a QC dimension's parent-facing hint.")
    out.append("const Map<String, String> qcParentHintKeys = <String, String>{")
    for group in spec.qc_groups:
        for d in group["dimensions"]:
            key = f"qc.{group['key']}.{d['key']}.parent_hint"
            out.append(f"  {dart_str(d['key'])}: {dart_str(key)},")
    out.append("};")
    out.append("")

    out.append("/// Whether a failing QC dimension blocks analysis and forces a re-record.")
    out.append("const Map<String, bool> qcDimensionIsBlocking = <String, bool>{")
    for group in spec.qc_groups:
        for d in group["dimensions"]:
            out.append(f"  {dart_str(d['key'])}: {dart_value(d['severity'] == 'blocking')},")
    out.append("};")
    out.append("")

    return "\n".join(out).rstrip() + "\n"


def _camel(key: str) -> str:
    """Return a lowerCamelCase Dart identifier for a snake_case spec key."""
    head, *rest = key.split("_")
    return head + "".join(part[:1].upper() + part[1:] for part in rest)
