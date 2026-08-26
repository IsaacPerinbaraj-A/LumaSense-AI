# packages/shared — the clinical model, defined once

Everything in build spec Section 2 — the six domains, the rating scales, the
participant groups, the timepoints, the capability flags, the nine clinical
variables, the five-activity protocol, the QC dimensions, the status vocabularies
and the verbatim clinical wording — is defined **exactly once**, in
[`spec/`](spec), and projected into Python, TypeScript and Dart by
[`codegen/`](codegen).

No clinical constant is ever hand-copied into application code. A domain label
lives in one file; a rating scale has one definition; the disclaimer exists as a
single string that three languages import.

```
spec/                    ← SINGLE SOURCE OF TRUTH (edit here)
  meta.json              product name, versions, participant-code format, locales
  wording.json           the four verbatim clinical strings (2.6, 2.9, 2.10, 2.11)
  roles.json             parent | slp | researcher | admin
  domains.json           the six communication domains, in fixed order (2.1)
  scales.json            domain rating 0–3, overall level 1–5, prompt level, confidence bands
  groups.json            G1 ID+CP · G2 ID+ASD · G3 ID+SLDD (2.4)
  timepoints.json        baseline · m6 · m12, plus follow-up due rules (2.7)
  capability_flags.json  the six safeguards and the masking rule (2.6)
  clinical_variables.json  the nine required baseline variables (2.5)
  statuses.json          every status enum, transition and colour token
  activities.json        the five-activity protocol and the recording spec (2.8)
  qc.json                every automatic video QC dimension (2.9)
  features_v1.json       behavioural feature schema v1 — 114 features
  i18n/ta.json           the Tamil catalogue, keyed to the spec inventory

codegen/                 ← the projector (standard library only)
  loader.py              loads, validates and hashes the spec
  render.py              deterministic literal renderers
  emit_python.py  emit_typescript.py  emit_dart.py  emit_i18n.py
  generate.py            CLI, with a --check mode for CI

python/lumasense_shared/     ← consumed by services/api, services/worker, pipeline, ml
  generated/constants.py     GENERATED
  masking.py                 the capability-masking safeguard (2.6)
  schemas/                   Pydantic v2 models shared across services

typescript/src/              ← consumed by apps/web
  generated/constants.ts     GENERATED
  masking.ts                 the same safeguard, for rendering decisions

dart/lib/                    ← consumed by apps/mobile
  src/generated/constants.dart  GENERATED
  src/recording_rules.dart      on-device pre-upload checks

generated/i18n/en.json · ta.json   GENERATED message catalogues
```

## Regenerating

```bash
python packages/shared/codegen/generate.py
```

Run it after **any** edit under `spec/`. CI runs the same script with `--check`
and fails if a generated file is stale, so a spec edit cannot land without its
mirrors. Generated files carry a do-not-edit banner and the spec digest.

Formatting note: run Prettier before regenerating. Prettier owns the formatting
of `spec/*.json`, and the digest is computed over the file bytes, so formatting
after generating leaves the digest stale.

## What the loader enforces

`codegen/loader.py` refuses to generate from an inconsistent specification, and
reports every problem at once rather than the first. Among the invariants:

- the four verbatim strings match their contractual English character-for-character;
- the six domains are present, in canonical order, numbered 1–6;
- the domain rating scale is exactly 0–3 and the overall level exactly 1–5;
- the overall level is flagged as **not an average** of the domain ratings;
- the six capability flags are present, and `masks_when` agrees with each flag's
  polarity — `uses_aac` is context-only and may never mask;
- all nine clinical variables are present, in form order, and all are required;
- every activity has a coherent `min ≤ target ≤ max` duration window;
- QC failure codes are unique and every status transition targets a real status;
- every feature references a declared kind, activity, part, domain, capability tag
  and scale, and **every domain has at least one contributing feature**;
- the Tamil catalogue covers the translatable inventory exactly — no missing key,
  no stale key, no blank string.

## The capability-masking rule (build spec 2.6)

The safeguard that makes this system usable for children with multiple
disabilities is implemented once per language, in `masking.py` / `masking.ts`:

> A behaviour whose capability flag is not satisfied is **masked** — excluded
> from features and from profiling, **never scored zero**. The UI shows
> **"Not physically demonstrable"** and never implies absent communication.

`null` means masked. `0` means the behaviour was scoreable and observed zero
times. A child with cerebral palsy may have clear communicative intent and joint
attention yet be unable to point; scoring that child 0 on pointing would record a
motor impairment as a communication impairment.

62 of the 114 declared features are maskable. The schema is deliberately built so
that **every domain retains at least one modality-independent feature under every
capability profile** — a child is never reported as unrateable. `test_masking.py`
holds that property as a test, so it survives future schema edits.

Mock mode obeys the same rule as real mode.

## Language surfaces

The three surfaces are intentionally not identical, because the three clients do
different work:

| Surface        | Carries                                                                     |
| -------------- | --------------------------------------------------------------------------- |
| **Python**     | everything — the API, worker, pipeline and ML layer all consume it          |
| **TypeScript** | everything the SLP web app renders, plus masking, minus Python-only helpers |
| **Dart**       | the activity protocol, recording spec, QC hints and verbatim wording        |

The parent app records and uploads video. It never computes behavioural features,
never profiles and never sees AI output, so the Dart surface deliberately omits
the feature schema and the audit vocabulary.

## Provisional content

The research protocol names several variables without enumerating them. Every
value set chosen here is marked `"provisional": true` in `spec/` and registered
in [`docs/CLINICAL_DECISIONS.md`](../../docs/CLINICAL_DECISIONS.md) for SLP
sign-off. Changing one is a single edit plus a codegen run — no call site moves.

The Tamil catalogue is complete and structurally validated, but requires review
by a native Tamil-speaking speech-language pathologist before field use.
