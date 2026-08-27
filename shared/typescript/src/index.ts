/**
 * Shared clinical model for LumaSense AI - TypeScript surface.
 *
 * The clinical constants of build spec Section 2 are defined exactly once, in
 * `packages/shared/spec/*.json`, and projected into Python, TypeScript and Dart by
 * `packages/shared/codegen`. Import them from here - never restate a domain label,
 * a scale value or a status string in application code.
 *
 * Regenerate after a spec edit:
 *     python packages/shared/codegen/generate.py
 */

export * from './generated/constants';
export * from './masking';
export * from './recording-rules';
