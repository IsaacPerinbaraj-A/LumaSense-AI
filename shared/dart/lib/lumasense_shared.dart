/// Shared clinical model for LumaSense AI - Dart surface.
///
/// The clinical constants of build spec Section 2 are defined exactly once, in
/// `packages/shared/spec/*.json`, and projected into Python, TypeScript and Dart
/// by `packages/shared/codegen`. Import them from here - never restate an
/// activity title, a duration bound or a status string in app code.
///
/// The Dart surface is deliberately narrower than the Python and TypeScript
/// ones. The parent app records and uploads video; it never computes behavioural
/// features, never profiles, and never sees AI output. So it carries the activity
/// protocol, the recording specification, the QC hints and the verbatim wording,
/// and not the feature schema or the audit vocabulary.
///
/// Regenerate after a spec edit:
///     python packages/shared/codegen/generate.py
library;

export 'src/generated/constants.dart';
export 'src/recording_rules.dart';
