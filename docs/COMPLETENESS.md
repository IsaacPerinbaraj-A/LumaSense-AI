# Completeness — what this system actually does

This document is the **P13 audit**. It records, component by component, what is
implemented, what is wired, what a user can reach, and what a test covers. It was
written by reading the code and running what could safely be run on a development
laptop, not by reading the phase table in `README.md`.

It exists because a large amount of this repository reads as finished. The phase
table marks P0–P10 done. Every subsystem has files with clinical docstrings, and
almost all of them import cleanly and pass their tests. That is not the same
thing as working, and the difference is the subject of this document.

Audited at commit `343ab17` on branch `feat/parent-web-ui`, 27 August 2026.

---

## 1. The standard applied

Each component is given one of four statuses.

| Status       | Meaning                                                                                   |
| ------------ | ----------------------------------------------------------------------------------------- |
| **complete** | Implemented **and** wired **and** reachable by a user **and** covered by a test.          |
| **partial**  | Implemented, but something real is missing: not wired, no test, an unexecuted branch.     |
| **stub**     | A placeholder. Returns a fixed value, or does nothing.                                    |
| **dead**     | Exists but nothing calls it, or it cannot execute — wrong path, wrong guard, no producer. |

Three rules were applied throughout.

**"The file exists" was not accepted as evidence.** For every component the call
path was traced backwards: who imports this, who calls that, which guard admits
the caller, and can any user reach the caller at all. A number of components that
look finished have no caller.

**A test that names a feature was not accepted as coverage.** A test asserting
`status_code == 201`, or asserting a policy while the app applies a different
one, was recorded as absent coverage. Where a test tolerates the failure it is
named for — `assert metric.skill >= -0.05` on a model with negative skill
(`backend/tests/ml/test_predict_and_quality.py:302`) — that is recorded too.

**Passing unit tests were not accepted as execution.** Section 2 lists what has
never run anywhere, in any environment, by any mechanism. It is placed first
deliberately.

This repository has already shipped four defects of exactly this shape: a helper
written for a route and never called, a script pointing at pre-restructure paths,
a vitest `include` that silently skipped every `.tsx` file, and a camera preview
assigned to a ref that was never mounted. The audit assumed there were more.
There were.

### Result

297 components were assessed.

| Status       | Count |
| ------------ | ----: |
| **complete** |    85 |
| **partial**  |   149 |
| **stub**     |     9 |
| **dead**     |    54 |

**The `complete` column must not be read as verified.** 24 of the original 105
`complete` verdicts were re-examined adversarially — the auditor's job was to
break the claim, not confirm it. **20 of the 24 failed** and were downgraded to
`partial`. That is a failure rate of five in six on the claims that were tested.
The remaining ~80 `complete` verdicts were not challenged, for budget reasons.
The audit did not record which four survived. The honest reading is therefore:
**any single `complete` row in this document has roughly a one-in-six chance of
surviving the same scrutiny.** Section 6 says what this means for the reader.

### Two findings were repaired after the audit ran

Commit `343ab17` (`fix: repair the paths the flat restructure left behind`)
landed after most of the audit and fixed two of its findings. Both are recorded
here in their corrected state:

- `mobile/pubspec.yaml:35` pointed `lumasense_shared` at `../../packages/shared/dart`,
  outside the repository. It now reads `../shared/dart`, which resolves.
- `scripts/process_video.sh:63` exported a `PYTHONPATH` naming two directories
  that no longer exist. It now exports `${REPO_ROOT}/backend`. Verified: with
  that path, `import lumasense_pipeline` succeeds.

Every other stale path the audit found is still present and is listed in §5.

---

## 2. What has never been executed

Everything in this section is code that exists, imports, and in most cases passes
tests — and has never run. This is the single most important section of the
document.

### 2.1 No video has ever been analysed

**No video has been through the analysis pipeline on any machine.**
`docs/CLINICAL_DECISIONS.md:393` states this outright, and the audit confirmed
it independently.

- The entire `backend/lumasense_pipeline/real/` package — 7 modules, ~2,180 lines
  — has never been imported by a test, a script or CI.
  `backend/tests/pipeline/test_laptop_safety.py` parses those files with the
  `ast` module as text; it never imports them.
- `RealAnalysisProvider` has never been constructed. The real branch of
  `backend/lumasense_pipeline/provider.py:98` has never been taken.
- No model weight has ever been loaded. `ModelPaths.resolve()` has never returned
  a path; there is no `models/` directory in the repository. `torch.load` has
  never opened the L2CS checkpoint, `YOLO()` has never opened `yolo11x.pt`,
  `whisper.load_model` has never opened `small.pt`.
- `ffprobe` and `ffmpeg` have never been invoked by this code. The truncation
  heuristic at `backend/lumasense_pipeline/real/decoding.py:113` — the sole basis
  of the QC `integrity` dimension — has never seen a real container.
- `torch`, `cv2`, `mediapipe`, `ultralytics`, `whisper`, `pyannote`, `numpy` and
  `sklearn` are all absent from `.venv`. Confirmed by direct check.
- `scripts/download_models.sh` has never verified a checksum: four of six
  manifest entries carry the literal string `PENDING` (lines 42, 43, 46, 48), and
  `verify()` refuses to proceed unless the operator sets `PIN_CHECKSUMS=1`.

### 2.2 No deployment component has ever run

`docker` is not installed on this machine. CI runs only
`docker compose config --quiet` (`.github/workflows/ci.yml:207`), which parses
the YAML and starts nothing.

Never run, anywhere: **Docker**, **docker compose**, **nginx**, **MinIO**,
**Redis**, **Celery**, **tusd**, **PostgreSQL from this codebase**, **WeasyPrint**.

Consequences that follow directly:

- `backend/lumasense_worker/tasks.py` (69 statements), `celery_app.py` and
  `db.py` (42 statements) are all at **0% coverage**. `celery` is not installed,
  so `tasks.py` is not even importable here. This is the entire execution
  substrate of the documented production deployment.
- No PDF has ever been rendered. `render_pdf`
  (`backend/lumasense_worker/report/render.py:347`) and the `pdf_available()`
  true branch have never executed. Every report this codebase has ever produced
  is the HTML fallback.
- Every one of the 14 shell blocks in `docs/RUNBOOK.md` is unexecuted. Every
  command in `docs/WORKSPACE_SETUP.md` §2–§9 is unexecuted.
- `alembic upgrade head` against a real database — see §2.5.

### 2.3 The mobile app has never been built

**No APK or IPA has ever been produced, and no screen has ever been displayed.**

- There is no `android/`, `ios/` or `web/` directory under `mobile/`. There is no
  `AndroidManifest.xml` declaring `CAMERA`, `RECORD_AUDIO` or `INTERNET`, no
  Gradle project, no `google-services.json`. An APK could not be produced without
  `flutter create .` regenerating the platform layer from scratch.
- `flutter` and `dart` are not installed on this machine. Every statement in this
  document about Dart code is read from source, not observed.
- `flutter pub get` could not succeed between commit `cf5c86d` (26 August) and
  `343ab17` (27 August) because of the broken path dependency. In that window
  `flutter analyze`, `dart format --set-exit-if-changed` and `flutter test` — the
  repository's only compile-level check on this code — did not run. **No one has
  type-checked the mobile code in its current layout.**
- No HTTP request has ever left the app. `signIn`, `me`, `linkedParticipants`,
  `createSession`, `createUpload` and `registerDevice` have never been invoked
  against a running API. The route mismatches in §3.8 were found by reading.
- The camera has never been opened, no tus upload has ever been performed, the
  SQLite upload queue has never held a row, and Firebase has never been
  initialised.

### 2.4 No parent has ever recorded anything, on either client

The parent journey does not run end to end on either platform.

- **The browser cannot open a camera.** `frontend/next.config.mjs:48` and
  `infra/nginx.conf:109` both send
  `Permissions-Policy: camera=(), microphone=()` on every response. An empty
  allowlist disables the feature for the origin itself, so `getUserMedia` can
  only reject. `CameraRecorder`'s capture path has never executed.
- **No recording session can be opened.** `POST /participants/{code}/sessions` is
  guarded by `ClinicianDep` (`backend/lumasense_api/api/routers/media.py:274`).
  The web app issues no POST to it; the only client that calls it
  (`mobile/lib/src/api/client.dart:95`) authenticates as a parent and is refused 403. Every session that exists came from `backend/scripts/seed_demo_data.py`.
- **The tus completion path has never run.** `transport` defaults to `tus`
  (`media.py:352`), and completion is recorded only by
  `POST /api/v1/internal/tus-hook`. Its two tests both assert
  `status_code in {401, 503}` — an assertion that holds whether or not the secret
  is configured — and neither ever sends a correct `X-Tus-Secret`. The body that
  writes `size_bytes`, `checksum`, `duration` and `QC_PENDING`
  (`media.py:610-627`) has never executed.
- **The pre-upload gate has never run in the browser.** `checkRecording()` and
  `canUpload()` in `shared/typescript/src/recording-rules.ts` — the rules that
  decide whether a family may send a recording — are called from exactly one
  place, `frontend/src/components/record/recording-review.tsx:116`, which is never
  rendered. The Python parity test reads that file as _text_ with regular
  expressions; pytest cannot execute TypeScript.

### 2.5 The database schema has never been created by its migration

Every test builds the schema with `Base.metadata.create_all` on in-memory SQLite
(`backend/tests/api/conftest.py:72` and `:99`). CI runs only
`alembic upgrade head --sql` (`.github/workflows/ci.yml:110`), an offline render
that connects to nothing and whose output is discarded to `/dev/null`.

- `upgrade()` had never created a table. `downgrade()` still never has, in any
  form.
- The online path of `backend/alembic/env.py` — `_run_async_migrations`, the
  asyncpg connect, and `CREATE SCHEMA IF NOT EXISTS lumasense` at `env.py:96` —
  is unreachable in offline mode and has never run.
- **No foreign key has ever been enforced.** Every SQLite test engine runs with
  `PRAGMA foreign_keys=0`; no PRAGMA or event listener exists anywhere in
  `backend/`. An orphan `Consent` row with a random `participant_id` commits
  without error. Every `ON DELETE CASCADE` and `ON DELETE SET NULL` in the schema
  — including the ones the withdrawal and retention design depends on — is
  unexecuted.
- JSONB has never been used: every JSON column in every test is SQLite's plain
  JSON via the `.with_variant` fallback.
- The PostgreSQL-only CHECK constraints
  `ck_participants_participant_code_format` and
  `ck_participants_dob_month_year_format` are `ddl_if`'d away on SQLite and have
  never been applied anywhere.

> **Disclosure.** During this audit an `alembic upgrade head` intended for a
> scratch SQLite file was executed while `LUMASENSE_DATABASE_MIGRATION_URL` in the
> untracked `backend/.env` still named the hosted database. `Settings.migration_url`
> (`backend/lumasense_api/settings.py:298`) prefers that variable over
> `LUMASENSE_DATABASE_URL`, so the override did not take. Alembic reported
> `Context impl PostgresqlImpl` and `Running upgrade -> 0001`, and no local
> database file was created. Revision `0001` and its 22 tables were therefore
> applied to the hosted database. Nothing further was run against it and no
> downgrade was attempted. **This must be verified and, if unintended, reverted
> before that database is treated as clean.** It is also evidence: alembic found
> the database at no revision and the `CREATE TABLE` statements did not collide,
> so the deployment schema did not exist before that moment.

### 2.6 The prognostic product has never produced a number

`PredictModel.predict` (`backend/lumasense_ml/predict/model.py:59`) is called
only by `backend/lumasense_ml/evaluate.py` and by tests. No Celery task, no
worker step and no API route invokes it. The Celery chain is four stages — qc,
detect, profile, report_refresh — and there is no predict stage.

The `prediction_results` table is written by exactly one thing in the repository:
`backend/scripts/seed_demo_data.py:916`, which draws `p_improve_overall` from
`rng.uniform(0.35, 0.65)`. `GET /api/v1/results/prediction/{code}`
(`backend/lumasense_api/api/routers/results.py:143`) therefore serves random
numbers to clinicians, carrying the same verbatim disclaimer as a real result.
On a real deployment it returns `409 prediction_not_available` forever.

134 KB of fitted prognostic weights in `backend/data/demo/predict-m6.json` and
`predict-m12.json` are read by nothing outside tests.

### 2.7 The masking safeguard has never fired from the model

The flagship safeguard of the build specification — a child who cannot
physically demonstrate a behaviour is shown **"Not physically demonstrable"**,
never a low score — is delivered at the feature level but never at the domain
level.

All 32 capability-flag combinations were enumerated. No domain ever loses all its
contributing features, so `masked_domain_flags()`
(`backend/lumasense_ml/engineering.py:300`) always returns `()`, and the
`UnratedReason.MASKED` branches at `profile/model.py:143` and
`predict/model.py:113` **cannot execute**. This is documented as a known issue at
`docs/CLINICAL_DECISIONS.md:369`, to the team's credit. The consequence is that
`DomainProfileResult.masked_by` is always empty from the model, the per-flag
masking explanation in the report
(`backend/lumasense_worker/report/render.py:199-205`) has never been rendered,
and the safeguard is delivered only by a separate implementation in
`backend/lumasense_api/services/masking.py`.

### 2.8 Nothing in the web app renders in a test

`frontend/vitest.config.mts` sets `environment: 'node'`, and `package.json` has
no jsdom, no `@testing-library` and no Playwright. The 145 passing frontend tests
exercise MSW handlers, `apiUpload` against a fake `XMLHttpRequest`, pure helpers
and the message catalogues.

**Not one page, layout, tab, panel or form has ever been rendered by anything
except a human clicking it.** All four previously shipped defects of this class
are ones only a render test catches.

### 2.9 Smaller things that have never run

- `POST /api/v1/auth/logout` — no backend test at all.
- `POST /api/v1/participants/{code}/consent` and `.../consent/withdraw` — no test
  and no client caller.
- `POST /api/v1/participants/{code}/follow-ups` — the sole caller of
  `ensure_schedule`. No client calls it, so no follow-up schedule has ever been
  created by a user action.
- `POST /api/v1/reports/{report_id}/download-url` — no test, no caller, and
  `Report.object_key` is never set by anything the API triggers.
- `POST /api/v1/auth/refresh` — implemented and tested, but no client exchanges a
  refresh token. A 30-minute access token expires mid-assessment with no renewal.
- `claim_job`, `finish_job`, `fail_job` (`backend/lumasense_worker/steps/base.py`)
  — no worker test creates or reads an `AnalysisJob` row. The bookkeeping that
  moves a job from `queued` to `running` to `succeeded` — the only thing the
  clinician's progress view reads — has never executed.
- `InlineJobQueue._run_chain` — the tests that claim to prove the inline chain
  call the stage functions directly. **No four-stage chain has ever run as a
  chain, in any process.**
- `analysis_provider()`'s `lru_cache` — monkeypatched out in every worker test.
- `shared/typescript/src/masking.ts` — 143 lines with no importer and no test.
- No retention job has ever been executed: nothing sets `executed_at` or deletes
  anything.
- No push notification has ever had a destination: `media.py:751` builds
  `PushMessage(device_token="")` because no device-token store exists.
- No database privilege hardening exists as an artefact: no `GRANT`, no `REVOKE`,
  no least-privilege role, despite `docs/DATABASE_DECISION.md:103` describing one
  in the present tense.

---

## 3. Subsystem by subsystem

Each table gives the component, its status, a file:line, and one sentence of
evidence. Rows marked **†** were claimed `complete` and were downgraded under
adversarial challenge.

### 3.1 `shared/` — the clinical single source of truth

15 components: 1 complete, 13 partial, 1 dead.

| Component                                                        | Status    | Evidence                                                  | Note                                                                                                                                                                                                                                                 |
| ---------------------------------------------------------------- | --------- | --------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `shared/spec/*.json` (13 documents + `i18n/ta.json`)             | partial † | `shared/codegen/loader.py:26`                             | 114 features, 271 translatable keys, digest `804ea9d5fdd4dff4` all reproduce — but `help_text`, `min_selected`, `materials`, `demonstration_types`, `overall_pass_rule` and several status fields are declared and projected by no emitter.          |
| `loader.py` — validation + content digest                        | partial † | `shared/codegen/loader.py:315`                            | ~30 invariants with 11 real mutation tests, but a locale declared with no catalogue passes validation, and the translation-coverage block at `:547` is skipped whenever any other problem exists.                                                    |
| `generate.py` (+ `--check`)                                      | partial † | `shared/codegen/generate.py:65`                           | `--check` returns 0 and gates CI at `.github/workflows/ci.yml:38`; the write path, the stale-file branch (exit 1) and the `SpecError` branch (exit 2) are covered by no test.                                                                        |
| Python mirror `backend/lumasense_shared/generated/constants.py`  | partial † | line 27                                                   | Genuinely consumed across four packages, but ~10 exported symbols have no Python caller, including `VIDEO_STATUS_TRANSITIONS`, whose comment says "any other transition is a bug" and which nothing reads.                                           |
| TypeScript mirror `shared/typescript/src/generated/constants.ts` | partial † | line 14                                                   | 30+ real importers and `tsc --noEmit` clean, but `export type MessageKey = string` at `:670` is hardcoded by the emitter and imported by nobody, so every clinical i18n key is an untyped string.                                                    |
| Dart mirror `shared/dart/lib/src/generated/constants.dart`       | partial   | line 39                                                   | Activities, recording spec, QC hints and locales are used by `mobile/`; eight enums and all four verbatim wording constants have zero consumers there.                                                                                               |
| i18n catalogues emitted into three trees                         | partial   | `shared/codegen/generate.py:78`                           | Web and backend copies are loaded and tested; the Dart copy is loaded only by `mobile/lib/src/l10n/clinical_strings.dart:41` and no test touches it.                                                                                                 |
| `shared/typescript/src/recording-rules.ts`                       | partial   | line 125                                                  | Wired to `recording-review.tsx:116`; no TypeScript test ever calls it.                                                                                                                                                                               |
| `shared/dart/lib/src/recording_rules.dart`                       | partial † | line 103                                                  | Wired and unit-tested, but four of its seven rules cannot fire because the app supplies literals, `canUpload` has zero callers, and its stated blocking/advisory policy is implemented nowhere.                                                      |
| Recording-rules parity test (TS vs Dart)                         | partial † | `backend/tests/shared/test_recording_rules_parity.py:124` | Ten tests pass; mutation testing showed six clinically meaningful drifts — including inverting the landscape check and swapping both duration bounds — leave all ten green, because it compares issue names, order and thresholds, never conditions. |
| `shared/typescript/src/masking.ts`                               | **dead**  | line 143                                                  | 143-line hand mirror of `masking.py` with no importer in any language and no test.                                                                                                                                                                   |
| `shared/openapi/lumasense-api.json`                              | complete  | `backend/scripts/export_openapi.py:30`                    | Regenerated in memory from `create_app()` and byte-identical to the committed file.                                                                                                                                                                  |
| `shared/README.md`                                               | partial   | line 56                                                   | Documents the regeneration command as `python packages/shared/codegen/generate.py`; that directory does not exist. The same stale prefix survives in `shared/spec/meta.json:2`.                                                                      |
| `shared/dart` Flutter asset declaration                          | partial   | `shared/dart/pubspec.yaml:22`                             | A `flutter: assets:` block in a package with no Flutter dependency; nothing verifies the asset path resolves at runtime.                                                                                                                             |
| Codegen quality gates (ruff/mypy)                                | partial † | `shared/codegen/generate.py:1`                            | Both clean, but `pyproject.toml:28` and `:110` exclude the generated mirror from both tools, and the CI lint job installs no runtime dependencies, so `mypy .` cannot pass as configured.                                                            |

### 3.2 Database, migrations and the demo seed

29 components: 1 complete, 22 partial, 2 stub, 4 dead.

| Component                              | Status    | Evidence                                             | Note                                                                                                                                                                                                                        |
| -------------------------------------- | --------- | ---------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| ORM models (22 tables)                 | partial † | `backend/lumasense_api/db/models/__init__.py:15`     | All 22 register and match the migration column-for-column, but two have no producer outside the seed and the schema-qualified branch is never exercised by any test.                                                        |
| Model/migration parity                 | partial † | `backend/alembic/versions/0001_initial_schema.py:56` | Zero column and index differences when diffed by hand; there is no parity test in the repository, so the next commit is unguarded.                                                                                          |
| Migration applied to a database        | partial   | `.github/workflows/ci.yml:110`                       | CI renders offline SQL only. See the disclosure in §2.5.                                                                                                                                                                    |
| Migration schema qualification         | partial   | `0001_initial_schema.py:101`                         | Every foreign key hardcodes `lumasense.users.id` while tables use the runtime `SCHEMA` variable; with a different or empty schema the render is unrunnable.                                                                 |
| Migration portability to SQLite        | **dead**  | `0001_initial_schema.py:68`                          | Two POSIX-regex CHECKs are emitted unconditionally, so the revision cannot run on SQLite despite its docstring.                                                                                                             |
| `downgrade()`                          | partial   | `0001_initial_schema.py:450`                         | Drop order matches the upgrade; nothing has ever executed it.                                                                                                                                                               |
| `alembic/env.py` offline path          | partial † | `backend/alembic/env.py:70`                          | Renders valid PostgreSQL, but emits no `CREATE SCHEMA`, so the output a DBA is told to apply fails on its first statement against a fresh database.                                                                         |
| `alembic/env.py` online path           | partial   | `backend/alembic/env.py:86`                          | Unreachable in the only mode CI uses.                                                                                                                                                                                       |
| `EncryptedString` identity vault       | complete  | `backend/lumasense_api/db/crypto.py:80`              | Raw SQL reads back Fernet ciphertext for all five identity columns while the ORM returns plaintext.                                                                                                                         |
| Vault crypto failure paths             | partial † | `backend/tests/api/test_crypto.py:71`                | Six failure paths are genuinely tested; the malformed-key branch has none, and a non-ASCII ciphertext column raises `UnicodeEncodeError` rather than the documented `VaultKeyError`.                                        |
| Vault key rotation                     | partial   | `backend/lumasense_api/db/crypto.py:47`              | `MultiFernet` lets an old key decrypt; no re-encryption pass or rotation script exists.                                                                                                                                     |
| `db/session.py get_session()`          | **dead**  | line 137                                             | Docstring calls it "the FastAPI dependency"; `api/deps.py:61` defines its own `get_db()` instead.                                                                                                                           |
| `build_engine()` PostgreSQL branch     | partial   | `backend/lumasense_api/db/session.py:66`             | Constructed in a test; `create_async_engine` does not connect, so no statement has crossed it.                                                                                                                              |
| Foreign keys / ON DELETE behaviour     | partial   | `backend/tests/api/conftest.py:67`                   | Never enforced anywhere — see §2.5.                                                                                                                                                                                         |
| Model CHECK constraints                | partial † | `backend/tests/api/test_models.py:70`                | Four safeguards are proved by `IntegrityError`; the enum test is satisfied by SQLAlchemy before the INSERT is sent, and the constraint the SLP route actually writes against (`ck_overall_levels_level_range`) has no test. |
| PostgreSQL-only constraints and types  | partial   | `backend/lumasense_api/db/models/participant.py:105` | Never exercised on the database they were written for.                                                                                                                                                                      |
| `seed()`: staff and parent roster      | partial † | `backend/scripts/seed_demo_data.py:538`              | 7 users are produced, but the roster test asserts email strings only and never selects `User.role`; three of the seven accounts have never been authenticated.                                                              |
| `seed()`: 12 participants across G1–G3 | partial † | `backend/scripts/seed_demo_data.py:195`              | Every count reproduces exactly; `main()`, `_reset()` and the four exit branches have zero coverage, and `_reset()` deletes every row in every table, not only seeded ones.                                                  |
| `seed()`: "videos in every status"     | partial   | `backend/scripts/seed_demo_data.py:194`              | Produces 4 of 6 statuses. `qc_pending` and `error` never appear, so `README.md:271` is false and the error state has no demo row.                                                                                           |
| `seed()`: analysis job coverage        | partial   | `backend/scripts/seed_demo_data.py:730`              | All 52 jobs are `stage=qc`; no failed-job screen has demo data.                                                                                                                                                             |
| `seed()`: timepoint coverage           | partial   | `backend/scripts/seed_demo_data.py:1032`             | All sessions are baseline, all follow-ups m6, all predictions m6 — the m12 half of the protocol has no row anywhere.                                                                                                        |
| `seed_demo_data.main()` / `--reset`    | partial   | `backend/scripts/seed_demo_data.py:1154`             | Every branch a human hits when running the script by hand is untested.                                                                                                                                                      |
| seed `sys.path` bootstrap              | partial † | `backend/scripts/seed_demo_data.py:37`               | Correct for the flat layout and verified by running the script; the branch is dead under pytest (conftest already set the path) so no test covers the fix.                                                                  |
| Prediction result tables               | partial   | `backend/lumasense_api/db/models/results.py:127`     | Written only by the demo seed; see §2.6.                                                                                                                                                                                    |
| Retention purge execution              | **stub**  | `backend/lumasense_api/api/routers/results.py:430`   | Rows are created and listed; nothing sets `executed_at` or deletes anything.                                                                                                                                                |
| Append-only audit log enforcement      | **stub**  | `docs/DATABASE_DECISION.md:103`                      | Documented in the present tense; no `GRANT`/`REVOKE` artefact exists in the repository.                                                                                                                                     |
| `make migrate` (container)             | **dead**  | `Makefile:160`                                       | Runs `alembic upgrade head` from `/srv`, where no `alembic.ini` exists.                                                                                                                                                     |
| `make seed` (container)                | **dead**  | `Makefile:164`                                       | Runs `python scripts/seed_demo_data.py`; the image has it at `/srv/backend/scripts/`.                                                                                                                                       |
| `lumasense_worker/db.py`               | partial   | `backend/lumasense_worker/db.py:72`                  | Genuinely used by both real queue paths; 0% coverage, and its psycopg engine has never opened a connection.                                                                                                                 |

### 3.3 `backend/lumasense_api/` — 11 routers, 54 surfaces

54 components: 31 complete, 19 partial, 1 stub, 3 dead.

This is the strongest subsystem in the repository. The role guards match their
docstrings throughout, and no route was found where the guard was looser than
documented. The failures are at the edges: routes with no client, seams with one
implementation, and a test suite that runs exclusively in mock mode.

| Component                                      | Status    | Evidence                              | Note                                                                                                                                                                                                        |
| ---------------------------------------------- | --------- | ------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `POST /auth/login`                             | partial † | `api/routers/auth.py:42`              | Constant-time dummy hash, audit committed before the 401, enumeration-identical responses asserted — but the rehash-on-login branch (`:108`) and the success audit entry (`:113`) have no test.             |
| `POST /auth/refresh`                           | partial   | `auth.py:133`                         | Correct and tested; no client ever calls it.                                                                                                                                                                |
| `POST /auth/logout`                            | partial   | `auth.py:179`                         | Called by the web app, no backend test, and records `AuditAction.LOGIN` with `detail={'event':'logout'}` because the vocabulary has no logout action.                                                       |
| `GET /auth/me`                                 | complete  | `auth.py:204`                         | Wired at `session.tsx:54` and tested.                                                                                                                                                                       |
| `GET /health`                                  | partial † | `api/routers/health.py:35`            | Public and used as the compose healthcheck; reads the process-global settings, so an app built in real mode reports `mode: mock`, and no test asserts `mode` or `version` at all.                           |
| `GET /health/ready`                            | partial   | `health.py:50`                        | No test and no automated caller; both branches were driven by hand during the audit and behave correctly.                                                                                                   |
| `GET /admin/users`                             | complete  | `api/routers/users.py:56`             | Wired and tested including the SLP-forbidden case.                                                                                                                                                          |
| `POST /admin/users`                            | partial † | `users.py:103`                        | No UI, no MSW handler and no dedicated test — the only exercise is a fixture asserting `201`; the 409 duplicate branch and the audit write have never executed.                                             |
| `PATCH /admin/users/{id}`                      | partial † | `users.py:152`                        | Exercised only by two fixtures that discard the response; the `cannot_demote_self` guard — the route's one safety property — has no test.                                                                   |
| `POST /auth/password`                          | partial   | `users.py:212`                        | Implemented and tested; no UI in the web app and no method on the Dart client.                                                                                                                              |
| `GET /admin/audit`                             | complete  | `users.py:263`                        | Wired to the admin page, twelve assertions across the suite.                                                                                                                                                |
| `GET /participants`                            | complete  | `api/routers/participants.py:163`     | Pagination and the unauthenticated sweep are tested.                                                                                                                                                        |
| `GET /participants/{code}`                     | complete  | `participants.py:234`                 | Lowercase-code and unknown-code cases tested.                                                                                                                                                               |
| `POST /participants`                           | complete  | `participants.py:291`                 | Nested identity/consent/baseline; the no-consent rejection is tested.                                                                                                                                       |
| `POST /participants/{code}/withdraw`           | complete  | `participants.py:383`                 | Wired at `queries.ts:222`; marks both participant and consent.                                                                                                                                              |
| `POST /participants/{code}/consent`            | **dead**  | `participants.py:447`                 | Re-consent at a new protocol version: no test, no caller.                                                                                                                                                   |
| `POST /participants/{code}/consent/withdraw`   | **dead**  | `participants.py:500`                 | No test, no caller.                                                                                                                                                                                         |
| `GET /participants/{code}/identity`            | complete  | `api/routers/identity.py:34`          | SLP-denied case and audit-on-read both asserted.                                                                                                                                                            |
| `PUT /participants/{code}/identity`            | complete  | `identity.py:96`                      | Tested with the encrypted round trip.                                                                                                                                                                       |
| `GET /participants/{code}/ratings`             | complete  | `api/routers/ratings.py:166`          | Wired and tested.                                                                                                                                                                                           |
| `PUT /participants/{code}/ratings/{timepoint}` | complete  | `ratings.py:187`                      | Twelve assertions including the researcher-write refusal.                                                                                                                                                   |
| `PUT /participants/{code}/overall-level/{tp}`  | complete  | `ratings.py:272`                      | Deliberately not derived from the six domains; tested.                                                                                                                                                      |
| `GET /participants/{code}/masking`             | complete  | `ratings.py:348`                      | Masked and unmasked cases tested.                                                                                                                                                                           |
| `GET .../masking/explanation`                  | complete  | `ratings.py:366`                      | Tested.                                                                                                                                                                                                     |
| `GET /follow-ups`                              | partial   | `api/routers/followups.py:72`         | Can only ever return rows the seed wrote.                                                                                                                                                                   |
| `POST /participants/{code}/follow-ups`         | partial   | `followups.py:126`                    | Sole caller of `ensure_schedule`; no client calls it.                                                                                                                                                       |
| `POST .../follow-ups/{tp}/complete`            | complete  | `followups.py:179`                    | Wired and tested three times.                                                                                                                                                                               |
| `GET /notifications`                           | complete  | `followups.py:241`                    | Scoped by `actor.id` in the query itself.                                                                                                                                                                   |
| `POST /notifications/{id}/read`                | complete  | `followups.py:297`                    | Ownership folded into the WHERE clause; someone else's notification is a 404.                                                                                                                               |
| `POST /notifications/read-all`                 | complete  | `followups.py:331`                    | Wired and tested.                                                                                                                                                                                           |
| `GET /dashboard`                               | complete  | `followups.py:349`                    | Counts on `size_bytes IS NOT NULL`, so a reserved slot does not enter the clinical queue.                                                                                                                   |
| `GET /participants/{code}/sessions`            | complete  | `api/routers/media.py:222`            | Guardian scoping tested on both sides.                                                                                                                                                                      |
| `POST /participants/{code}/sessions`           | partial   | `media.py:274`                        | Backend-complete and heavily tested; **no working client** — see §2.4.                                                                                                                                      |
| `POST /sessions/{id}/uploads`                  | complete  | `media.py:329`                        | Re-raises the guardian 404 as `session_not_found`; all four refusals tested.                                                                                                                                |
| `PUT /uploads/{id}/content`                    | complete  | `media.py:436`                        | The best-covered route in the service: 21 test references covering 413, 415, 400, two 409s, role and family refusals, and that no temp file survives any path.                                              |
| `POST /internal/tus-hook`                      | partial   | `media.py:582`                        | Only its refusals are tested, and with an assertion that cannot fail; the success body has never run.                                                                                                       |
| `POST /videos/{id}/playback-url`               | complete  | `media.py:628`                        | Researcher exclusion asserted; the audit stores the expiry, not the URL.                                                                                                                                    |
| `GET /videos/{id}/qc`                          | partial   | `media.py:679`                        | Guard excludes `PARENT` while the payload carries `parent_hints` — the text written for families is unreachable by any family.                                                                              |
| `POST /videos/{id}/rerecord`                   | partial   | `media.py:714`                        | Route and audit tested; the push nudge is inert (`device_token=""`).                                                                                                                                        |
| `POST /videos/{id}/analyse`                    | complete  | `media.py:766`                        | 202 with job rows in the same transaction; both 409s tested, against `MockJobQueue` only.                                                                                                                   |
| `GET /videos/{id}/jobs`                        | complete  | `media.py:848`                        | Wired and asserted.                                                                                                                                                                                         |
| `GET /media/{key:path}`                        | partial   | `api/routers/media_files.py:44`       | Its one test runs under `MockStorage`, so the `isinstance` check returns 404 before the signature is examined; driven by hand under local storage it serves 200 for a valid token and 404 for a forged one. |
| `GET /me/children`                             | complete  | `api/routers/parent.py:50`            | Nine tests cover ownership, withdrawn children, reserved-vs-recorded slots and the absence of clinical content.                                                                                             |
| `GET /results/profile/{code}`                  | complete  | `api/routers/results.py:75`           | Wired and tested including the empty case.                                                                                                                                                                  |
| `GET /results/prediction/{code}`               | complete  | `results.py:143`                      | Tested — against seeded rows containing fabricated numbers (§2.6).                                                                                                                                          |
| `GET /reports`                                 | complete  | `results.py:210`                      | `pdf_available` derived from `object_key`.                                                                                                                                                                  |
| `POST /reports`                                | partial   | `results.py:264`                      | Writes the row, returns 202, enqueues nothing — there is no `get_queue` call in the module.                                                                                                                 |
| `POST /reports/{id}/download-url`              | **dead**  | `results.py:317`                      | No test, no caller, and guarded by `ClinicalDep`, so a researcher may fetch a report PDF while `MediaDep` bars the same researcher from video.                                                              |
| `GET /admin/retention`                         | complete  | `results.py:383`                      | Wired and tested four times.                                                                                                                                                                                |
| `AuthProvider` seam                            | partial   | `api/deps.py:90`                      | One implementation, no mode switch, and it reads the process-global settings rather than the injected ones.                                                                                                 |
| `StorageProvider` seam                         | partial   | `storage/__init__.py:30`              | Three implementations behind one env switch; `media_files.py:61` `isinstance`-checks `LocalStorage`, so the seam leaks into a router.                                                                       |
| `JobQueue` seam                                | partial   | `jobs/__init__.py:26`                 | Cleanly swappable; all 303 API tests run `MockJobQueue`.                                                                                                                                                    |
| `PushSender` seam                              | **stub**  | `push/__init__.py:151`                | `FcmPushSender.send` logs a warning and returns `False` unconditionally.                                                                                                                                    |
| OpenAPI schema                                 | complete  | `shared/openapi/lumasense-api.json:1` | Diffed key by key against `create_app().openapi()`: 49 operations, zero differences.                                                                                                                        |

### 3.4 `backend/lumasense_pipeline/` — LumaSense Detect

40 components: 10 complete, 22 partial, 1 stub, 7 dead. Every `partial` in the
`real/` half means "written, never executed".

| Component                                  | Status   | Evidence                                          | Note                                                                                                                                                                        |
| ------------------------------------------ | -------- | ------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `get_provider()` factory                   | partial  | `provider.py:88`                                  | Mock branch exercised; real branch never constructed anywhere.                                                                                                              |
| `config.resolve_mode`                      | complete | `config.py:47`                                    | Defaults to mock, rejects unknown values, legacy alias honoured, directly tested.                                                                                           |
| `PipelineConfig.from_env`                  | partial  | `config.py:164`                                   | No test, and it never reads `ffmpeg_binary`/`ffprobe_binary` from the environment.                                                                                          |
| `ModelPaths.resolve`                       | partial  | `config.py:121`                                   | Raises a pointed `ConfigError`; has never run, and there is no `models/` directory.                                                                                         |
| `MockAnalysisProvider.run_qc`              | complete | `mock/provider.py:55`                             | Executed for all five activities: 16/16 QC dimensions every time, deterministic, scenario-forceable.                                                                        |
| `MockAnalysisProvider.extract_features`    | complete | `mock/provider.py:81`                             | Executed for A1–A5: 22/30/24/26/36 keys, exactly the schema-v1 counts.                                                                                                      |
| `mock/qc.py generate_qc_report`            | complete | `mock/qc.py:65`                                   | Iterates `QC_DIMENSIONS` itself, so all 16 are always emitted.                                                                                                              |
| `mock/generator.py` latent generation      | complete | `mock/generator.py:41`                            | Derives 114 keys from domain latents then reconciles per activity — clinically coherent, not a fixed-value stub.                                                            |
| `mock/rng.py` determinism                  | complete | `mock/rng.py:26`                                  | SHA-256 seeding, so output is stable across processes.                                                                                                                      |
| `mock/scenarios.py resolve_scenario`       | complete | `mock/scenarios.py:135`                           | Eleven scenarios, weighted default draw, error on a typo.                                                                                                                   |
| `domain_ability_summary`                   | **dead** | `mock/generator.py:433`                           | Docstring names two consumers; a repo-wide grep finds zero callers.                                                                                                         |
| `profile_for_capabilities`                 | **dead** | `mock/generator.py:444`                           | Returns its argument unchanged; no callers.                                                                                                                                 |
| `ScenarioCatalogue`                        | **dead** | `mock/scenarios.py:167`                           | Nothing constructs it.                                                                                                                                                      |
| `RealAnalysisProvider._analyse`            | partial  | `real/provider.py:106`                            | The whole detection pass. Imports cleanly; never constructed.                                                                                                               |
| `decoding.probe`                           | partial  | `real/decoding.py:54`                             | Complete including a 60s timeout and a truncation heuristic; never executed.                                                                                                |
| `decoding.iter_frames`                     | partial  | `real/decoding.py:166`                            | Stride/timestamp arithmetic has no test.                                                                                                                                    |
| `decoding.extract_audio`                   | partial  | `real/decoding.py:226`                            | No subprocess timeout, unlike `probe` — a malformed audio track hangs a worker indefinitely.                                                                                |
| `pose.PoseEstimator`                       | partial  | `real/pose.py:88`                                 | Returns one whole-frame pose labelled `child_pose` without checking it belongs to the child track.                                                                          |
| `gaze.HeadPoseEstimator`                   | partial  | `real/gaze.py:103`                                | `real/provider.py:151` passes the full frame; `estimate()`'s docstring says it takes a cropped face. Nothing crops for it.                                                  |
| `gaze.GazeEstimator`                       | partial  | `real/gaze.py:138`                                | Does crop the largest face — which with a kneeling parent is the parent; confidence hard-coded to 1.0.                                                                      |
| Vendored L2CS wiring                       | partial  | `vendor/l2cs/__init__.py:53`                      | Genuinely wired with the published 90-bin config; never loaded against real weights.                                                                                        |
| `objects.ObjectDetector`                   | partial  | `real/objects.py:134`                             | Loads Ultralytics YOLO11x; the module docstring still claims YOLOX via MMDetection.                                                                                         |
| `objects.ByteTrackTracker`                 | partial  | `real/objects.py:210`                             | `frame_rate` is placed inside the args namespace, where Ultralytics is unlikely to read it — the buffer is probably sized for 30 fps while sampling runs at 12.             |
| `objects.assign_child_and_parent`          | partial  | `real/objects.py:315`                             | Pure Python, unit-testable, no test.                                                                                                                                        |
| Audio VAD (Silero)                         | partial  | `real/audio.py:194`                               | Loads via `torch.jit`; never executed.                                                                                                                                      |
| Audio diarisation (pyannote)               | **stub** | `real/audio.py:141`                               | `self._diarizer` is loaded and then never used. Speaker attribution is an FFT dominant-pitch split that returns `unknown` for every segment when the spread is under 60 Hz. |
| Audio speech-likeness (Whisper)            | partial  | `real/audio.py:251`                               | Language hard-coded to `ta`; transcribes a 30s padded window per voiced segment.                                                                                            |
| `gesture.recognise`                        | partial  | `real/gesture.py:68`                              | Emits five behaviour kinds and is called without the `part` argument, so every event carries `part=None`.                                                                   |
| `gesture.detect_alternating_gaze`          | partial  | `real/gesture.py:246`                             | Pure Python, wired, untested.                                                                                                                                               |
| `qc/runner.build_report`                   | partial  | `qc/runner.py:86`                                 | Docstring claims the policy is identical in both modes; mock uses its own flat thresholds instead, and this file has never executed.                                        |
| `real/provider._measure` scorers           | partial  | `real/provider.py:257`                            | `lighting_score` is the body-detection rate, not any luminance measure; `stability_score`'s 40.0-pixel divisor is an unvalidated constant.                                  |
| `features/extractors.py` (five extractors) | partial  | `features/extractors.py:405`                      | Executed by hand during this audit and `verify_complete` passes for every activity; mock bypasses the package entirely and real mode has never run it.                      |
| Protocol markers (5 kinds)                 | **dead** | `features/extractors.py:38`                       | The comment says "the orchestrator inserts" them; the only occurrences of those strings in the repository are their own definition lines.                                   |
| `features/base.events_within`              | **dead** | `features/base.py:132`                            | No caller.                                                                                                                                                                  |
| `DetectionTimeline.first_after`            | **dead** | `contracts.py:153`                                | No caller.                                                                                                                                                                  |
| `HeadPose.angular_distance_to`             | **dead** | `real/gaze.py:44`                                 | No caller; `looks_at()` uses per-axis differences.                                                                                                                          |
| `orchestrator.analyse` / `analyse_many`    | complete | `orchestrator.py:60`                              | Mode-agnostic QC-then-features gate, exercised end to end in mock.                                                                                                          |
| Worker provider caching                    | complete | `backend/lumasense_worker/steps/provider.py:21`   | `lru_cache(1)` with a reset hook, imported and exercised in mock.                                                                                                           |
| Laptop-safety guarantee                    | complete | `backend/tests/pipeline/test_laptop_safety.py:97` | AST scan plus clean-subprocess assertions; independently confirmed that importing every `real/*` module loads zero heavy packages.                                          |
| `scripts/process_video.sh`                 | partial  | `scripts/process_video.sh:63`                     | **Repaired in `343ab17`.** The `PYTHONPATH` now names `backend/` and the import succeeds; the script itself still has no test and has never analysed a video.               |

### 3.5 `backend/lumasense_ml/` — LumaSense Profile and Predict

26 components: 9 complete, 8 partial, 3 stub, 6 dead.

| Component                                 | Status   | Evidence                                 | Note                                                                                                                                                                                                 |
| ----------------------------------------- | -------- | ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Capability-masked feature engineering     | partial  | `engineering.py:81`                      | Masking is genuinely per behaviour and sets `None`, never 0 — but lines 122–123 also append merely-absent features to `masked_names`, collapsing two states the schema says must never be collapsed. |
| `masked_names` → `masked_feature_keys`    | partial  | `profile/model.py:104`                   | Reproduced: a fully-capable child missing one activity produced 16–18 keys reported as withheld with `masked_by=()`.                                                                                 |
| `_encode_clinical`                        | partial  | `engineering.py:171`                     | Correct shape; no test exercises it directly.                                                                                                                                                        |
| `OrdinalModel`                            | complete | `ordinal.py:109`                         | Masked features are dropped and the score renormalised by available weight mass, with a 0.25 floor; directly tested.                                                                                 |
| `BinaryModel`                             | partial  | `ordinal.py:251`                         | Round-trip tested; the "conformal interval" is one global quantile applied to every participant, not a per-instance conformal set.                                                                   |
| `ProfileModel.profile`                    | complete | `profile/model.py:66`                    | Wired into the worker and exercised end to end against the demo bundle and a SQLite database.                                                                                                        |
| Whole-domain masking                      | **dead** | `engineering.py:300`                     | Cannot fire — see §2.7.                                                                                                                                                                              |
| `ClinicalDecisionRule` (overall level)    | complete | `profile/overall.py:89`                  | Proven to be a pattern reading, not an average: two profiles with identical means yield different levels.                                                                                            |
| `OrdinalOverallLevelModel`                | **dead** | `registry.py:132`                        | Fitted and shipped inside the demo bundle; `prefer_ordinal_overall` is never passed `True`.                                                                                                          |
| `default_overall_strategy()`              | **dead** | `profile/model.py:191`                   | Exported and never called.                                                                                                                                                                           |
| Profile explanations                      | complete | `explain.py:59`                          | Exact Shapley values for a linear model, masked features omitted, guarded by a test that explanations never cite a masked feature.                                                                   |
| `explain_prediction`                      | **dead** | `explain.py:164`                         | No caller, and `PredictionResult` has no field to carry the output.                                                                                                                                  |
| `shap_values`                             | **stub** | `explain.py:196`                         | Three lines behind a lazy import with no caller; `shap` is not installed.                                                                                                                            |
| MAPIE conformal calibration               | **stub** | `predict/train.py:134`                   | Exists only as a word in a docstring, a `NotImplementedError` message and a requirements pin. `README.md:276` marks "SHAP + MAPIE" done.                                                             |
| `PredictModel.predict`                    | partial  | `predict/model.py:59`                    | Implemented, tested and correct about ceilings; no worker step and no route calls it.                                                                                                                |
| Synthetic cohort generator                | complete | `synthetic.py:82`                        | Deterministic, shares the pipeline's latent model, and regenerates all three committed bundles byte-for-byte.                                                                                        |
| Pure-Python estimator                     | partial  | `fitting.py:217`                         | Reproduces the shipped bundles exactly; no test file imports it — 402 lines with zero direct coverage.                                                                                               |
| `profile/train.py --demo`                 | complete | `profile/train.py:40`                    | Ran it; regenerates `data/demo/profile.json` semantically identical to the committed file.                                                                                                           |
| `profile/train.py --real`                 | partial  | `profile/train.py:110`                   | `mord`, `numpy`, `sklearn` and `mlflow` are all absent; every function carries `pragma: no cover`.                                                                                                   |
| `predict/train.py --real`                 | **stub** | `predict/train.py:147`                   | Raises `NotImplementedError` with an honest explanation.                                                                                                                                             |
| `evaluate.py`                             | complete | `evaluate.py:130`                        | Ran it at n=200; it honestly prints "NO BETTER THAN BASE RATE" for both prediction horizons.                                                                                                         |
| `registry.py` bundle load/save            | complete | `registry.py:95`                         | Loads all three demo bundles; `_DATA_DIR` resolves correctly after the restructure.                                                                                                                  |
| `available_bundles()`                     | **dead** | `registry.py:206`                        | Docstring says it is "surfaced by the admin page"; there is no admin page, no route and no test.                                                                                                     |
| `data/demo/profile.json`                  | complete | `backend/data/demo/profile.json`         | Loads, scores, reproduces from source, and is the bundle the worker actually serves.                                                                                                                 |
| `data/demo/predict-m6.json` / `-m12.json` | **dead** | `backend/data/demo/predict-m6.json`      | 134 KB of fitted weights read by nothing outside tests.                                                                                                                                              |
| `scripts/tune_calibration.py`             | partial  | `backend/scripts/tune_calibration.py:14` | Imports and runs; its own usage string and three other references point at `ml/tune_calibration.py`, which does not exist.                                                                           |

### 3.6 `backend/lumasense_worker/` — the four-stage chain

30 components: 10 complete, 15 partial, 5 dead. The `steps/` half is genuinely
well covered. The half that is not `steps/` has never run at all.

| Component                                  | Status   | Evidence                                         | Note                                                                                                                                                            |
| ------------------------------------------ | -------- | ------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `steps/qc.py` (stage 1)                    | complete | `steps/qc.py:34`                                 | 100% statement coverage; a QC failure is stored as a succeeded stage with `passed=False` and writes a durable notification with the verbatim re-record message. |
| `steps/detect.py` (stage 2)                | complete | `steps/detect.py:38`                             | Refuses a QC-failed recording (tested) and stores masked features as explicit nulls.                                                                            |
| `steps/profiling.py` (stage 3)             | complete | `steps/profiling.py:56`                          | 94% covered; refuses on `InsufficientEvidenceError` rather than thinning out.                                                                                   |
| `steps/report.py` (stage 4)                | complete | `steps/report.py:56`                             | 98% covered against the real HTML renderer; deletes the scratch file in a `finally` block.                                                                      |
| `blocking_reason`                          | partial  | `steps/base.py:224`                              | Only the `QC_FAILED` branch has executed; the "earlier stage did not complete" query has never returned a value.                                                |
| `claim_job` / `finish_job` / `fail_job`    | partial  | `steps/base.py:141`                              | Zero tests and zero execution — see §2.9.                                                                                                                       |
| `steps/clinical.py`                        | complete | `steps/clinical.py:35`                           | Exercised by the qc/detect/profile tests, including refusal when a participant has no baseline.                                                                 |
| `steps/provider.py analysis_provider`      | partial  | `steps/provider.py:22`                           | Monkeypatched out in every worker test; the caching seam has never executed.                                                                                    |
| `steps/provider.py reset_provider`         | **dead** | `steps/provider.py:31`                           | Documented as "used by tests that switch modes"; no caller anywhere.                                                                                            |
| `report/snapshot.py build_snapshot`        | complete | `report/snapshot.py:81`                          | Refuses with no profile, keeps unrated domains out of both lists, enforces disjointness.                                                                        |
| `snapshot._predictions`                    | partial  | `report/snapshot.py:333`                         | No test creates a `PredictionResult` row, so no snapshot has ever carried predictions.                                                                          |
| `render.py build_html`                     | complete | `report/render.py:92`                            | Every string comes from the catalogue or a verbatim spec constant.                                                                                              |
| `render.py _rating_cell` masked wording    | partial  | `report/render.py:196`                           | The per-flag explanation has never been rendered.                                                                                                               |
| `render.py _predictions_section`           | partial  | `report/render.py:268`                           | Never reached; the prognosis section has never been produced.                                                                                                   |
| `render.py render` HTML fallback           | complete | `report/render.py:317`                           | The path actually exercised, both incidentally and explicitly.                                                                                                  |
| `render.py render_pdf`                     | partial  | `report/render.py:347`                           | Never executed; WeasyPrint is installed in no environment this repository can run.                                                                              |
| `tasks.py`                                 | partial  | `tasks.py:163`                                   | 0% coverage, all 69 statements missed; not importable here.                                                                                                     |
| `celery_app.py`                            | partial  | `celery_app.py:41`                               | 0% coverage; correct on inspection, constructed nowhere.                                                                                                        |
| `db.py task_session` / `build_engine`      | partial  | `db.py:119`                                      | 0% coverage; the layer both real queue paths depend on.                                                                                                         |
| `db.py dispose_engine`                     | **dead** | `db.py:135`                                      | No caller; `celery_app.py` registers no shutdown signal.                                                                                                        |
| `storage.py fetched_video`                 | complete | `storage.py:27`                                  | Exercised by every qc and detect test; scratch directory removed in a `finally`.                                                                                |
| `storage.py probe_object`                  | **dead** | `storage.py:55`                                  | Documented as "used before a retry"; no caller, so a purged recording burns every retry.                                                                        |
| `inline.py enqueue_analysis`               | partial  | `inline.py:63`                                   | Tested only with `_run_chain` monkeypatched away.                                                                                                               |
| `inline.py _run_chain` / `_record_failure` | partial  | `inline.py:100`                                  | Never executed — see §2.9.                                                                                                                                      |
| `inline.py cancel`                         | **dead** | `inline.py:167`                                  | Nothing calls `JobQueue.cancel`, and dropping the thread handle would not stop the thread.                                                                      |
| `MockJobQueue`                             | complete | `backend/lumasense_api/jobs/mock.py:24`          | The only queue any test process builds.                                                                                                                         |
| `CeleryJobQueue`                           | partial  | `jobs/celery_backend.py:33`                      | Never executed, including the parent-walk that reconstructs per-stage task ids.                                                                                 |
| `InlineJobQueue`                           | partial  | `jobs/__init__.py:34`                            | Reachable only when set by hand; its one real method has never run.                                                                                             |
| `JobQueue.cancel` (all three)              | **dead** | `jobs/provider.py:87`                            | Declared on the protocol, implemented three times, invoked never.                                                                                               |
| Chain wiring: route → queue → job rows     | partial  | `backend/lumasense_api/api/routers/media.py:812` | The inline queue starts its thread before the job rows are added and before the transaction commits.                                                            |

### 3.7 `frontend/` — the Next.js web application

40 components: 7 complete, 28 partial, 5 dead. Almost every `partial` here means
the same thing: it is wired and it has never been rendered by a test.

| Component                                      | Status   | Evidence                                          | Note                                                                                                                                            |
| ---------------------------------------------- | -------- | ------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| Route `/` (role router)                        | partial  | `app/page.tsx:33`                                 | Correctly sends a parent to `/record`; bypassed by the login page and covered by no test.                                                       |
| Route `/login`                                 | partial  | `app/login/page.tsx:62`                           | Redirects every successful sign-in to `/dashboard` regardless of role.                                                                          |
| Login demo-account hint                        | partial  | `app/login/page.tsx:153`                          | Hardcodes three staff emails and omits both parent accounts, so the parent journey cannot be demoed without reading the fixture file.           |
| Route `/dashboard`                             | partial  | `app/dashboard/page.tsx:28`                       | Any query failure collapses to one "something went wrong" alert.                                                                                |
| Route `/participants`                          | partial  | `app/participants/page.tsx:44`                    | Filters, paging and the role-gated enrol button are wired; no render test.                                                                      |
| Route `/participants/new`                      | partial  | `app/participants/new/page.tsx:72`                | No route-level role guard: a researcher fills the whole wizard and is refused only on submit.                                                   |
| Route `/participants/[code]` + 7 tabs          | partial  | `app/participants/[code]/page.tsx:51`             | The tab list is identical for every clinical role.                                                                                              |
| Route `/follow-ups`                            | partial  | `app/follow-ups/page.tsx:38`                      | Wired; no test renders it.                                                                                                                      |
| Route `/uploads`                               | partial  | `app/uploads/page.tsx:32`                         | Derives the QC queue client-side from the participants list, capped at 100 with no paging.                                                      |
| Route `/notifications`                         | **dead** | `app/notifications/page.tsx:34`                   | Absent from every nav section and from the bell popover; reachable only by typing the URL.                                                      |
| Route `/admin/users`                           | partial  | `app/admin/users/page.tsx:21`                     | Read-only: an administrator cannot create or deactivate an account from the web.                                                                |
| Route `/admin/audit`                           | partial  | `app/admin/audit/page.tsx:92`                     | Renders raw enum keys (`identity_read`) although a localised label exists for all 25 actions in both locales.                                   |
| Route `/admin/retention`                       | partial  | `app/admin/retention/page.tsx:28`                 | Labels every query failure "You do not have permission".                                                                                        |
| Route `/admin/settings`                        | partial  | `app/admin/settings/page.tsx:54`                  | Renders `data.version`, which the MSW handler never returns.                                                                                    |
| Route `/record`                                | partial  | `app/record/page.tsx:28`                          | Withdrawn, open-session and nothing-to-do states all handled; no test renders it.                                                               |
| Route `/record/[code]`                         | partial  | `app/record/[code]/page.tsx:80`                   | Builds the list from `ACTIVITY_KEYS` and reports per-activity state; only the MSW side is tested.                                               |
| Route `/record/[code]/[activity]`              | partial  | `app/record/[code]/[activity]/page.tsx:113`       | Instructions → camera → review → send is fully wired; no step has ever been rendered.                                                           |
| Upload-ticket reuse / loss detection           | partial  | `app/record/[code]/[activity]/page.tsx:82`        | The logic that stops every dropped connection minting an empty Video row is module-private with no test.                                        |
| Record-area role guard                         | complete | `app/record/layout.tsx:33`                        | Narrows to `isParent()`, matching `ParentDep`; the MSW handler enforces the same 403.                                                           |
| `CameraRecorder` capture path                  | **dead** | `frontend/next.config.mjs:48`                     | The app serves itself `Permissions-Policy: camera=()`, so `getUserMedia` can only reject.                                                       |
| `CameraRecorder` resource helpers              | complete | `components/record/camera-recorder.test.tsx:136`  | `releaseCapture`, `claimStream`, `hasAudioEvidence`, `peakRmsWith`, `autoStopDurationS` and `faultFor` are pure, exported and genuinely tested. |
| `CapturedRecording.audioPeakRms`               | **dead** | `components/record/camera-recorder.tsx:674`       | Measured and passed to `onCaptured`; no screen reads it.                                                                                        |
| `AUDIO_SILENCE_RMS` export                     | **dead** | `components/record/camera-recorder.tsx:110`       | Exported for a screen that does not import it.                                                                                                  |
| `ActivityInstructions` / `RecordingSteps`      | partial  | `components/record/activity-instructions.tsx:113` | Instructions come from the catalogue; the must-capture and environment checklists are raw English with `lang="en"`.                             |
| `RecordingReview` (pre-upload gate)            | partial  | `components/record/recording-review.tsx:116`      | The only caller of `checkRecording`/`canUpload`, and never rendered.                                                                            |
| `activity-status.ts`                           | partial  | `components/record/activity-status.ts:44`         | Correctly treats a reserved slot as no footage; zero tests, despite existing to stop two screens disagreeing.                                   |
| Upload error classification                    | partial  | `components/record/upload-progress.tsx:111`       | Maps codes, statuses and three fallbacks and gates the retry button; no test.                                                                   |
| `apiUpload` (XHR uploader)                     | complete | `lib/api/upload.test.ts:106`                      | Headers, progress, non-JSON failure bodies, abort and listener release all exercised.                                                           |
| `AppShell` role-aware navigation               | partial  | `components/layout/app-shell.tsx:106`             | Sections filtered by role, matching the API guards; nothing tests it.                                                                           |
| `NotificationBell`                             | partial  | `components/layout/notification-bell.tsx:29`      | Re-implements two query hooks inline with a hand-written cache key, and offers no way through to `/notifications`.                              |
| Session / auth provider                        | partial  | `lib/auth/session.tsx:49`                         | Restore, sign-in and sign-out work; nothing calls `/auth/refresh`.                                                                              |
| `canSeeClinicalData` / `isAdmin` / `canRecord` | **dead** | `lib/auth/session.tsx:146`                        | None of the three is called anywhere.                                                                                                           |
| MSW parent handlers                            | complete | `mocks/handlers-parent.ts:361`                    | Role guard, guardian scoping, 404-not-403, transport negotiation, media type, cap, empty body, withdrawal and second-fill, covered by 30 tests. |
| MSW guard parity with the real API             | complete | `mocks/handlers-parent.ts:479`                    | Every mocked route matches its FastAPI dependency; no route was found where the mock is looser.                                                 |
| MSW `/health` handler                          | partial  | `mocks/handlers.ts:489`                           | Omits `version` — the one place the mock is a weaker contract than the API.                                                                     |
| `mocks/server.ts`                              | partial  | `mocks/server.ts:12`                              | Docstring says it intercepts Next's server rendering; nothing calls `server.listen()` outside tests.                                            |
| Compile-time OpenAPI parity                    | partial  | `lib/api/parity.ts:50`                            | Asserts eight schemas; `ParticipantCreate`, the largest payload the app sends, is not among them.                                               |
| Clinical-key guard test                        | complete | `lib/catalogue-keys.test.ts:81`                   | Shape-agnostic scan of every interpolated and literal clinical key; re-run independently with no unresolvable key found.                        |
| i18n catalogue wiring (EN/TA)                  | complete | `i18n/request.ts:80`                              | Collision-throwing `nest()`, locale from cookie, both locales asserted to cover the same keys with verbatim clinical wording.                   |
| `error.tsx` / `not-found.tsx`                  | partial  | `app/not-found.tsx:44`                            | The 404 page's only action is "back to dashboard", a route a guardian cannot use.                                                               |

### 3.8 `mobile/` — the Flutter parent app

28 components: 3 complete, 11 partial, 1 stub, 13 dead.

> **No verdict in this table has been checked by a compiler.** `flutter` and
> `dart` are not installed on this machine, and nothing in `mobile/` has been
> analysed since the flat-layout restructure. The three `complete` rows rest on
> tests that have not run in that time. Treat the whole table as read, not
> observed.

| Component                                       | Status   | Evidence                               | Note                                                                                                                                                                                               |
| ----------------------------------------------- | -------- | -------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `pubspec.yaml` path dependency                  | partial  | `mobile/pubspec.yaml:35`               | **Repaired in `343ab17`** — now `../shared/dart`, which exists. Whether `flutter pub get` now resolves has not been verified, because there is no Dart toolchain here.                             |
| Android / iOS platform projects                 | **dead** | `mobile/`                              | There is no `android/`, `ios/` or `web/` directory. No manifest, no Gradle project, no APK is producible.                                                                                          |
| Mobile CI job                                   | partial  | `.github/workflows/ci.yml:168`         | Blocked on the broken path dependency for the whole window between `cf5c86d` and `343ab17`; may now run, unverified.                                                                               |
| `LoginScreen` → `POST /auth/login`              | partial  | `screens/login_screen.dart:46`         | Route and field names match the server; there is no auth gate — `app.dart:32` hardcodes `home: LoginScreen()` and `ApiClient.hasSession` has zero callers.                                         |
| Token refresh / sign-out                        | **dead** | `storage/secure_store.dart:37`         | `readRefreshToken` and `signOut` have zero callers; when the access token expires every call 401s with no recovery.                                                                                |
| `HomeScreen` → `GET /me/children`               | partial  | `screens/home_screen.dart:44`          | The route exists and was added for this call, but `LinkedParticipant.fromJson` discards `open_session_id` — the one field that would let the app upload into the child's session.                  |
| `HomeScreen` → `GET /auth/me`                   | complete | `screens/home_screen.dart:72`          | Field names match; failure is deliberately swallowed because the greeting is a courtesy.                                                                                                           |
| `registerDevice` → `POST /notifications/device` | **dead** | `api/client.dart:127`                  | No such route exists on the server; every registration is a 404 caught and discarded.                                                                                                              |
| `PushService.register`                          | **dead** | `push/push_service.dart:50`            | `Firebase.initializeApp()` is never called and there is no `firebase_options.dart`, so the first call throws and is swallowed.                                                                     |
| `PushService.onMessage` / `onMessageOpened`     | **dead** | `push/push_service.dart:59`            | Zero subscribers; the five `push.*` strings in both catalogues are never displayed.                                                                                                                |
| `ConsentScreen`                                 | partial  | `screens/consent_screen.dart:36`       | Correctly reachable and honestly worded; no test of any kind.                                                                                                                                      |
| `SessionScreen`                                 | partial  | `screens/session_screen.dart:29`       | Makes no API call: progress is an in-memory `Set` that resets, so "Continue recording" always shows zero of five.                                                                                  |
| `createSession`                                 | **dead** | `api/client.dart:95`                   | Zero callers, and doubly unreachable — the route is guarded by `ClinicianDep`, so a guardian token is refused 403.                                                                                 |
| `createUpload`                                  | **dead** | `api/client.dart:112`                  | Zero callers. Route, query parameter and default transport are all correct.                                                                                                                        |
| `RecordScreen` camera preview                   | **dead** | `screens/record_screen.dart:178`       | `CameraPreview` appears nowhere in the repository. A parent records the child blind.                                                                                                               |
| `RecordScreen` "keep this recording"            | **stub** | `screens/record_screen.dart:186`       | `onKeep` is `Navigator.pop(true)` and nothing else. The captured video is abandoned on device storage.                                                                                             |
| `UploadQueue` (SQLite offline queue)            | **dead** | `storage/upload_queue.dart:152`        | Correctly written; `enqueue` has zero callers, so no row can enter the table.                                                                                                                      |
| `TusClient`                                     | partial  | `upload/tus_client.dart:71`            | A correct-looking tus 1.0.0 implementation with resume; reachable only through an `Uploader` that drains an empty queue.                                                                           |
| `Uploader.drain`                                | **dead** | `screens/uploads_screen.dart:50`       | Constructed only by one screen, and `pending()` always returns empty.                                                                                                                              |
| `Uploader` retry backoff                        | **dead** | `upload/uploader.dart:144`             | `backoffFor` is referenced only by a test; `drain()` sends everything immediately with no scheduling.                                                                                              |
| Endpoint selection vs `UploadTicket`            | partial  | `upload/uploader.dart:94`              | Uploads go to a build-time constant; `UploadTicket.fromJson` drops `upload_mode` entirely.                                                                                                         |
| On-device pre-upload checks                     | partial  | `screens/record_screen.dart:131`       | Feeds the rule engine `faceVisibleRatio: 1`, `lightingScore: 1`, `hasAudioTrack: true` as literals. Only duration and frame size are measured, and frame size falls back to a hardcoded 1920×1080. |
| `meetsRecordingSpec` / `frameRateAcceptable`    | **dead** | `recording/camera_controller.dart:144` | Called only from a test; no app path enforces the 1080p minimum at capture time.                                                                                                                   |
| `CameraBlock.notLandscape`                      | **dead** | `recording/camera_controller.dart:23`  | Never thrown; the landscape refusal the module is built around does not exist.                                                                                                                     |
| `SecureStore`                                   | complete | `storage/secure_store.dart:16`         | Encrypted storage on both platforms, delete rather than overwrite on clear, and an inspection test forbidding `shared_preferences`.                                                                |
| EN/TA interface strings                         | complete | `l10n/strings.dart:18`                 | Both catalogues key-for-key complete with parity, substitution and fallback tests — several of which cover UI that does not exist.                                                                 |
| `ClinicalStrings` loader                        | partial  | `l10n/clinical_strings.dart:42`        | The asset files exist and are declared; untestable here because `rootBundle` needs a running Flutter binding.                                                                                      |
| `no_tracking_test.dart` (DPDP guard)            | partial  | `test/no_tracking_test.dart:49`        | A well-aimed inspection test over `pubspec` and every `lib/*.dart` file; gated behind the same `flutter pub get`.                                                                                  |

### 3.9 `docs/` and `README.md`

35 components: 13 complete, 11 partial, 1 stub, 10 dead. "Dead" here means the
document describes a repository state that no longer exists.

| Component                                            | Status   | Evidence                                 | Note                                                                                                                                                                       |
| ---------------------------------------------------- | -------- | ---------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `README.md` repository layout block                  | **dead** | `README.md:116`                          | Describes `apps/`, `services/`, `pipeline/`, `ml/` — four top-level directories that are absent.                                                                           |
| `README.md` phase row P12                            | **dead** | `README.md:281`                          | Marked ⬜ while every listed deliverable exists and is CI-validated.                                                                                                       |
| `README.md` phase row P13                            | partial  | `README.md:282`                          | Correctly ⬜ before this document; `README.md:129` and `docs/README.md:12` both listed `COMPLETENESS.md` as though it existed.                                             |
| `README.md` phase row P11                            | partial  | `README.md:280`                          | Marked "✅ code", a marker used nowhere else and defined by no legend.                                                                                                     |
| `README.md` on the parent web recorder               | **dead** | `README.md:39`                           | Says parents record "in the mobile app"; the browser recorder appears in no row, node or sentence.                                                                         |
| `README.md` architecture diagram                     | partial  | `README.md:59`                           | Subgraph labels still name `services/`, `pipeline/`, `ml/`; the direct-PUT upload path is absent.                                                                          |
| "WORKSPACE_SETUP lands in (P12)"                     | **dead** | `README.md:238`                          | Future tense for a 352-line document that has existed since 26 August.                                                                                                     |
| `README.md` mock-mode section                        | complete | `README.md:197`                          | `LUMASENSE_MODE`, the `MULCOM_MODE` alias and `NEXT_PUBLIC_API_MODE` all match the code and are asserted by a test.                                                        |
| `README.md` verbatim clinical wording                | complete | `README.md:189`                          | Both fixed strings reproduced exactly and pinned by a test.                                                                                                                |
| `README.md` secrets-scan claim                       | complete | `.github/workflows/ci.yml:261`           | The job exists and does what is claimed.                                                                                                                                   |
| `README.md` codegen/CI claim                         | complete | `.github/workflows/ci.yml:38`            | Verified by running it.                                                                                                                                                    |
| `docs/API.md` route coverage                         | partial  | `docs/API.md:86`                         | Documents 42 of 44 paths; `GET /media/{key}` and `POST /reports/{id}/download-url` are live and documented nowhere.                                                        |
| `docs/API.md` login rate-limit claim                 | partial  | `docs/API.md:28`                         | nginx does limit it; there is no application-level limiter anywhere in `backend/lumasense_api`.                                                                            |
| `docs/API.md` `/me/children` field table             | complete | `docs/API.md:121`                        | All nine fields match the schema name for name.                                                                                                                            |
| `docs/API.md` upload section                         | complete | `docs/API.md:247`                        | Transport parameter, upload-mode table, 512 MiB default, media-type allow-list and every error code match the route.                                                       |
| `docs/API.md` parity.ts claim                        | complete | `docs/API.md:397`                        | Real type assertions inside the typecheck's include set.                                                                                                                   |
| `docs/CLINICAL_DECISIONS.md` open-questions register | complete | `docs/CLINICAL_DECISIONS.md:227`         | 1–18 with no gaps or duplicates; every cross-reference resolves.                                                                                                           |
| `docs/CLINICAL_DECISIONS.md` §2.20                   | complete | line 393                                 | Matches `backend/requirements-gpu.txt` exactly and is honest that no video has been processed.                                                                             |
| `docs/CLINICAL_DECISIONS.md` §2.21                   | complete | line 466                                 | Every cited artefact verified, including the constant names and both threshold values in both languages.                                                                   |
| `docs/CLINICAL_DECISIONS.md` §4 key count            | partial  | line 580                                 | States 264 translatable keys; there are 271, and nothing checks it.                                                                                                        |
| `docs/RUNBOOK.md` 413 diagnosis row                  | **dead** | `docs/RUNBOOK.md:112`                    | States nginx keeps its 1 MB default on `/api/v1/`; `infra/nginx.conf:145` sets `client_max_body_size 512m` on the upload location.                                         |
| `docs/RUNBOOK.md` everyday ops                       | partial  | `docs/RUNBOOK.md:13`                     | Service names, queue names, font packages and the `-c backend/alembic.ini` flag all check out; no command has ever been run.                                               |
| `docs/RUNBOOK.md` camera troubleshooting             | **dead** | `infra/nginx.conf:109`                   | The proxy blocks `getUserMedia` outright and no document mentions it; there is no symptom row for a camera that will not start.                                            |
| `docs/WORKSPACE_SETUP.md` §11 GPU compatibility      | **dead** | `docs/WORKSPACE_SETUP.md:319`            | Names `torch==2.5.1`, `mmcv`, `mmdet` and a `pipeline/requirements.txt`; all were replaced by the Blackwell migration.                                                     |
| `docs/WORKSPACE_SETUP.md` §1 hardware table          | **dead** | `docs/WORKSPACE_SETUP.md:17`             | Requires "Ada (RTX 40) or older" and warns Blackwell does not work.                                                                                                        |
| `docs/WORKSPACE_SETUP.md` §6 weights                 | **dead** | `docs/WORKSPACE_SETUP.md:242`            | Points at `pipeline/README.md`; the file is `backend/lumasense_pipeline/README.md`.                                                                                        |
| `docs/WORKSPACE_SETUP.md` §3b single-machine         | partial  | `docs/WORKSPACE_SETUP.md:126`            | The section closest to how the system is actually run; written in Windows path syntax inside an Ubuntu-first document, and never executed end to end.                      |
| `docs/README.md` index                               | partial  | `docs/README.md:5`                       | Calls `API.md` "generated from the OpenAPI schema" when it is hand-written, and credits `RUNBOOK` with sections it does not contain.                                       |
| `docs/COMPLETENESS.md`                               | complete | this file                                | Was referenced from three places and had never been written. Resolved by this document.                                                                                    |
| `docs/DATA_DICTIONARY.md`                            | complete | `docs/DATA_DICTIONARY.md:32`             | Every table named exists, the six video statuses match, and the inverted polarity of `upper_limb_restricted` is stated correctly.                                          |
| `docs/DATABASE_DECISION.md`                          | complete | `docs/DATABASE_DECISION.md:12`           | The hosted-Postgres decision matches reality: compose defines no postgres service.                                                                                         |
| `docs/SECURITY_NOTES.md` "Not yet applicable" list   | partial  | `docs/SECURITY_NOTES.md:134`             | Three of four items have since shipped; only pip-audit and CSP remain genuinely open.                                                                                      |
| `scripts/README.md`                                  | **dead** | `scripts/README.md:5`                    | Documents `seed_demo_data.py` as living in `scripts/`; it is at `backend/scripts/`.                                                                                        |
| Makefile targets the docs point at                   | partial  | `Makefile:91`                            | `make ml-tune` runs `python ml/tune_calibration.py`; `PYTHONPATH` at `Makefile:10` names `shared/python`, `pipeline` and `ml`, none of which exist.                        |
| Automated verification of documentation              | **stub** | `backend/tests/test_repo_scaffold.py:89` | The only documentation test greps `README.md` for five literal strings. It passed throughout, while the layout block, the phase table, §11 and the 413 row were all wrong. |

---

## 4. How mock mode and real mode run

A reader should be able to start the system in either mode from this section
alone. Nothing here is aspirational: every branch point is a file and a line.

### 4.1 The variables

| Variable                               | Values                       | Default                  | Decides                                                          |
| -------------------------------------- | ---------------------------- | ------------------------ | ---------------------------------------------------------------- |
| `LUMASENSE_MODE` (alias `MULCOM_MODE`) | `mock` \| `real`             | `mock`                   | The analysis pipeline, and the fallback for the two seams below. |
| `LUMASENSE_STORAGE_MODE`               | `mock` \| `local` \| `real`  | follows `LUMASENSE_MODE` | Which storage backend serves video.                              |
| `LUMASENSE_QUEUE_MODE`                 | `mock` \| `inline` \| `real` | follows `LUMASENSE_MODE` | Whether analysis actually executes.                              |
| `LUMASENSE_DATABASE_URL`               | SQLAlchemy URL               | unset                    | SQLite vs PostgreSQL engine construction.                        |
| `LUMASENSE_DB_SCHEMA`                  | string                       | `lumasense`              | Whether tables are schema-qualified. Empty disables it.          |
| `LUMASENSE_MODEL_DIR`                  | path                         | unset                    | Which ML bundle directory is loaded.                             |
| `LUMASENSE_TUS_ENDPOINT`               | URL                          | empty                    | Whether an upload ticket can offer tus.                          |
| `LUMASENSE_FCM_CREDENTIALS_PATH`       | path                         | unset                    | Whether the FCM sender is constructed at all.                    |
| `NEXT_PUBLIC_API_MODE`                 | `real` \| anything else      | not `real`               | Whether the browser talks to MSW or to the API.                  |

The mobile app has **no mode seam**. Its endpoints are fixed at compile time by
`--dart-define` (`mobile/lib/src/config.dart:10` and `:16`), both defaulting to
Android-emulator loopback addresses. A build made without the defines points at a
developer's machine rather than refusing to run; the `isConfigured` guard at
`config.dart:25`, whose comment says it exists so "a misconfigured build cannot
silently send a real family's recording somewhere unintended", has zero readers.

`shared/` also has no mode seam. Its only mode-aware contribution is the
per-feature `mock: [low, high]` range in `shared/spec/features_v1.json`.

### 4.2 The branch points

| Seam                 | File:line                                                                                                         |
| -------------------- | ----------------------------------------------------------------------------------------------------------------- |
| Analysis pipeline    | `backend/lumasense_pipeline/provider.py:93` (`if resolved.mode is AnalysisMode.MOCK`), resolved at `config.py:61` |
| Storage              | `backend/lumasense_api/storage/__init__.py:30-59`                                                                 |
| Job queue            | `backend/lumasense_api/jobs/__init__.py:26-49`                                                                    |
| Push                 | `backend/lumasense_api/push/__init__.py:151`                                                                      |
| Upload transport     | `backend/lumasense_api/api/routers/media.py:408` (caller-supplied, not a mode variable)                           |
| Database engine      | `backend/lumasense_api/db/session.py:76` (`if resolved.is_sqlite`)                                                |
| Schema qualification | `backend/lumasense_api/db/base.py:40`, `settings.py:228`                                                          |
| ML bundle directory  | `backend/lumasense_ml/registry.py:195-203`                                                                        |
| Web client           | `frontend/src/lib/api/client.ts:17` and `:22`, consumed at `app/providers.tsx:52`                                 |

No router contains a mode branch of its own; every one goes through
`get_storage()`, `get_queue()` or `get_push_sender()`. Authentication has no mode
seam at all — `JwtAuthProvider` is built unconditionally at
`backend/lumasense_api/api/deps.py:90`.

### 4.3 Mock mode

**This is the only configuration anything in this repository has ever run in.**

- The pipeline constructs `MockAnalysisProvider`. **The video file is never
  opened**; `video.path` may be absent or point at nothing. QC emits all 16
  dimensions from a per-video quality latent plus a named scenario, using its own
  flat thresholds (`mock/qc.py:39-40`) rather than the shared policy in
  `qc/runner.py`. Features are derived directly from the `FEATURES` registry and
  reconciled per activity; `features/` and `qc/runner.py` are not touched.
- `MockStorage` remembers key names only. `playback_url` returns
  `https://mock-storage.local/playback/{key}` for any key, with no file behind
  it, and never raises for a missing object. `GET /media/{key}` short-circuits to
  404 at `media_files.py:61` because the storage object is not a `LocalStorage`.
- `MockJobQueue` records a chain with deterministic task ids and runs nothing.
  `POST /videos/{id}/analyse` writes four `AnalysisJob` rows and flips the video
  to `PROCESSING`; **nothing ever advances them**. The worker subsystem is
  entirely inert.
- `MockPushSender` appends to a list.
- `LUMASENSE_TUS_ENDPOINT` is empty, so every upload ticket falls back to
  `upload_mode='direct'`.
- Database: `sqlite+aiosqlite://` with `LUMASENSE_DB_SCHEMA=''`. No pooling, no
  TLS, no prepared-statement workarounds; tables unqualified; JSONB degrades to
  JSON; PostgreSQL-only CHECKs skipped; **foreign keys silently unenforced**.
  Schema comes from `create_all`, never from Alembic.
- ML: no trained bundle exists, so `backend/data/demo/` is loaded. Those bundles
  carry `metadata.mode='mock'`, which is stamped onto every result and into the
  database.
- Web: `IS_MOCK_MODE` is true for any value other than `real`. The tree is
  wrapped in `MswProvider`, which registers a Service Worker and serves the
  handlers. Every request is real `fetch`/XHR traffic intercepted at the network
  layer, so request shaping is genuinely exercised. Two divergences from the real
  API: `/health` omits `version`, and there is no handler at all for
  `POST /participants/{code}/sessions`.

### 4.4 Real mode

**Every claim in this subsection is read from the code. None of it has run.**

- The pipeline constructs `RealAnalysisProvider`, which probes with `ffprobe`,
  samples frames at 12 fps / 720p through OpenCV, and runs five context managers
  per video — MediaPipe pose/hands/face, SixDRepNet, L2CS, Ultralytics YOLO11x,
  ByteTrack — then assigns child and parent by median box height, recognises
  gestures, derives alternating gaze, and if the container has audio runs Silero
  VAD, a pitch-based speaker split and Whisper. Weights come from `ModelPaths`;
  `pyannote_segmentation` is loaded and never used; MediaPipe loads none.
- Storage `local`: `LocalStorage` writes real files under
  `LUMASENSE_LOCAL_STORAGE_PATH`, `playback_url` mints an HMAC token signed with
  the JWT secret pointing at `/api/v1/media/{key}?token=…`, and that route
  verifies and streams with `no-store` and `nosniff`. It raises `StorageError`
  for a missing object, which no router catches, so a stale row yields 500.
- Storage `real`: `MinioStorage` issues presigned URLs and `/media/{key}` answers
  404 for everyone by design.
- Queue `inline`: a daemon thread runs the four stage functions in order against
  `lumasense_worker.db.task_session`. **Two defects block this today**: the
  thread starts before the job rows are committed (`media.py:813` vs `:816-826`),
  and `psycopg` is in neither `backend/requirements.txt` nor
  `requirements-real.txt`.
- Queue `real`: `CeleryJobQueue` builds a chain of four immutable signatures,
  routed to `lumasense.gpu` (qc, detect) and `lumasense.cpu` (profile,
  report_refresh).
- Push: `FcmPushSender` is constructed only with `LUMASENSE_MODE=real` and FCM
  credentials, and its `send()` logs a warning and returns `False` without
  transmitting anything.
- Database: `postgresql+asyncpg` takes `session.py:80-90` — pool pre-ping,
  pool 5/overflow 5, recycle 1800, both prepared-statement caches disabled for
  the transaction pooler, TLS unless the host is loopback.
  `LUMASENSE_DB_SCHEMA=lumasense` qualifies every table.
- ML: **identical code path.** A bundle whose metadata says `mode='real'` would
  be scored by the same pure-Python models and every result labelled "real".
  Nothing validates that claim; the label is a JSON field, not a verified fact.
- Web: `NEXT_PUBLIC_API_BASE_URL` is used, MSW is never imported, and the
  demo-credentials block is not rendered. Everything else is byte-for-byte the
  same code. `NEXT_PUBLIC_*` values are inlined at build time, so switching modes
  requires a rebuild. **No CI job builds or tests the web app in real mode** —
  `.github/workflows/ci.yml:146` pins `mock` for both `npm test` and
  `npm run build`.

---

## 5. Gaps, by severity

### High

**H1 — No video has ever been analysed, and the real pipeline has no test that
executes any of it.**
2,180 lines in `backend/lumasense_pipeline/real/` have never run. Four of six
model weights have no pinned checksum, so the first real-mode setup will be done
with integrity verification explicitly disabled. _What goes wrong:_ the first
recording of a real child is the first execution of every line in the detection
path, on a clinician's schedule, with no baseline of expected output.

**H2 — Even if it ran, real mode cannot produce most of feature schema v1.**
Four independent defects compound. (a) Nothing in the repository emits protocol
marker events, though `features/extractors.py:38` declares five and says the
orchestrator inserts them — so name-call response, RJA probe, prompt level and
the entire imitation block are 0 by construction. (b) The recogniser produces 6
behaviour kinds; the extractors query 33. Measured against a maximally rich
timeline, **62 of 108 non-session features cannot be non-zero in real mode no
matter what the child does** — and they reach the profiler as genuine zeros, not
as masked values. (c) pyannote is loaded and never called, so speaker
attribution is an FFT pitch split that returns `unknown` for every segment when
the spread is under 60 Hz. (d) Pose, gaze and head pose run on the whole frame
and are stored as `child_*` without any binding to the child's track, so a
parent's reach or gaze can be scored as the child's. _What goes wrong:_ a
clinically confident-looking profile computed from mostly structural zeros, with
some of the non-zero evidence belonging to the wrong person.

**H3 — LumaSense Predict does not exist as a product path, and the endpoint
serves fabricated numbers.**
`PredictModel.predict` has no caller in the API or the worker. The only writer of
`prediction_results` is `backend/scripts/seed_demo_data.py:916`, using
`rng.uniform(0.35, 0.65)`. The frontend has a prognosis panel, the report has a
prediction section, and the API carries the same verbatim AI disclaimer over
these numbers as it would over real ones. Separately, running
`python -m lumasense_ml.evaluate --cohort 200` reports **skill −1.1% at m6 and
−0.7% at m12 — worse than a constant equal to the base rate**, on a synthetic
cohort drawn from the generator the models were fitted on, and the guarding test
asserts `skill >= -0.05`, so a model with zero predictive value passes. _What
goes wrong:_ a clinician reads a prognosis for a child that is either a random
number (demo) or a 409 forever (production), and the model behind it has no
demonstrated skill.

**H4 — No user can open a recording session, so the parent journey cannot
start.**
`POST /participants/{code}/sessions` is `ClinicianDep`; the web app never calls
it and the mobile client calls it as a parent and is refused. There is no MSW
handler either, so it does not exist in mock mode. _What goes wrong:_ every
parent screen is permanently in its empty state, `open_session_id` is null, and
the upload ticket route is unreachable outside tests and seeded data.

**H5 — The web app disables its own camera.**
`frontend/next.config.mjs:48` and `infra/nginx.conf:109` both send
`Permissions-Policy: camera=(), microphone=()`. An empty allowlist disables the
feature for the origin itself. `faultFor()` maps the resulting rejection to
`permissionDenied`, so the parent is told to check their browser's site settings
— advice that can never work. `docs/CLINICAL_DECISIONS.md:466` asks NIEPMD to
accept a degraded browser recording; under the shipped configuration they would
get no recorder at all. _What goes wrong:_ the flagship feature of this branch
captures nothing, in every deployment, and the runbook has no symptom row for it.

**H6 — The mobile app's capture-to-upload chain is severed, and the app has
never been built.**
`onKeep` at `mobile/lib/src/screens/record_screen.dart:186` is
`Navigator.pop(true)` and nothing else — it never creates an upload ticket, never
enqueues, and never records the file path. Everything downstream (`UploadQueue`,
`TusClient`, `Uploader`, `UploadsScreen`, the tusd sidecar, the post-finish hook)
is correctly written and permanently unreachable. There is no `android/` or
`ios/` project, so no APK is producible. Three of the six documented on-device
quality checks are fed hardcoded passing literals, so the claim in
`docs/CLINICAL_DECISIONS.md` §2.21 that the phone checks six things and the
browser five is not true of this code — the phone measures two. _What goes
wrong:_ a family records their child, the file is abandoned on device storage,
and the app reports success.

**H7 — The database schema has never been created by its migration, and foreign
keys have never been enforced.**
Two defects are already visible in the rendered SQL: foreign keys hardcode
`lumasense.` targets while tables use the runtime `SCHEMA` variable, and two
POSIX-regex CHECKs are emitted unconditionally so the revision is
PostgreSQL-only despite its docstring. Neither can surface in `--sql` mode, and
there is no integration test that would catch a third. Every `ON DELETE CASCADE`
the privacy and retention design rests on is unexecuted. See also the disclosure
in §2.5. _What goes wrong:_ the first `alembic upgrade head` is against a live
clinical database, and the first cascade fires on real data with no undo.

**H8 — The worker's production substrate is at 0% coverage and cannot run as
packaged.**
`tasks.py`, `celery_app.py` and `db.py` are 122 statements, none executed. The
inline queue — the mode `docs/WORKSPACE_SETUP.md:147` recommends — starts its
worker thread before the API commits the job rows, so `claim_job` can find
nothing and the chain runs to completion with all four rows left at `queued`; and
`psycopg` is not in the API image's requirements, so against PostgreSQL it fails
inside a swallowed `try` block. _What goes wrong:_ a clinician watches a progress
view that never starts while a profile quietly appears, or nothing happens at all
and no error reaches any screen.

**H9 — No PDF report has ever been rendered, and the disclaimer is English-only.**
`render_pdf` has never executed; every report produced by this codebase is the
HTML fallback, and `results.py:313` still hardcodes `pdf_available=False`. The
verbatim spec strings — report title, the build-spec disclaimer, the intervention
priorities heading — are English-only constants, not catalogue lookups, so a
Tamil report carries Tamil domain labels next to an English disclaimer. The one
test that names this asserts only that the Tamil output differs from the English
one. _What goes wrong:_ the deliverable of the whole system has never been
produced in its delivered format, and the most safety-critical sentence on a
document handed to a Tamil-speaking family is unreadable to them.

**H10 — Nothing in the web app renders in a test, and the highest-consequence
browser rules have no test at all.**
145 green frontend tests cover handlers, an XHR shim, pure helpers and
catalogues. `checkRecording`/`canUpload`, `activity-status.ts` and the upload
error/retry classification — which decide whether a family is told a recording is
acceptable, whether an activity shows as done, and whether they are invited to
re-send 90 MB the server already refused — have zero tests. The Dart twin of the
recording rules is behaviourally tested; the browser twin is not, and the parity
test that supposedly covers it was shown to pass through six clinically
meaningful condition inversions. _What goes wrong:_ the class of defect this
repository has already shipped four times is invisible to the suite, and a wrong
answer costs a session with a child that cannot be repeated that day.

**H11 — The thresholds that decide the headline clinical number are not
registered where the code says they are.**
`profile/overall.py:76` states that every threshold is "registered in
docs/CLINICAL_DECISIONS.md for SLP sign-off". §2.11 registers the overall-level
_labels_ only; the criteria that produce level 1 through 5, including the AAC
shortcut, appear nowhere. Separately, §2.15 registers
`MIN_EVIDENCE_FRACTION = 1/3` in `services/masking.py`, while the thresholds that
actually decide whether the AI rates a domain live in the ML layer, are different
(`MIN_AVAILABLE_WEIGHT_RATIO = 0.25`, `MIN_DOMAIN_EVIDENCE = 3`,
`MIN_ACTIVITIES = 2`) and are unregistered. And a domain unrated because masking
removed its evidence is reported as `insufficient_evidence`, which tells a family
to record again — for a child who cannot point, no re-recording will fix it.
_What goes wrong:_ an SLP signs off a constant that does not govern the model,
and a family is asked to repeat a recording that cannot help.

**H12 — Two documents in the same folder give opposite answers about whether the
system can run at all.**
`docs/WORKSPACE_SETUP.md` §1 and §11 tell NIEPMD that RTX 50-series cards cannot
run real mode and name a `torch==2.5.1` / mmcv / mmdet stack in a
`pipeline/requirements.txt` that does not exist.
`docs/CLINICAL_DECISIONS.md` §2.20 and `backend/requirements-gpu.txt` record the
opposite: the pipeline was migrated specifically onto Blackwell.
`README.md`'s layout block, diagram and phase table describe a repository that no
longer exists, and the browser recorder appears nowhere in it. `docs/RUNBOOK.md:112`
sends an operator debugging a 413 to the wrong layer. _What goes wrong:_ someone
plans the deployment from these documents, rejects the correct hardware, and
debugs a real upload failure in nginx while the API's own cap is what rejected it.

**H13 — Configuration seams that are documented as isolating do not isolate.**
`create_app(settings=…)` propagates nothing but `cors_origin_list`; every router
reads the process-global `get_settings()`, so the API test suite depends on the
untracked `backend/.env` for its JWT secret, and CI sets no
`LUMASENSE_JWT_SECRET`. Separately, `shared/` exists so that no clinical constant
is hand-copied — and `backend/lumasense_api/services/followups.py:29-39`
restates the follow-up offsets and both window constants as local literals,
`schemas/participants.py:72` declares `age_months` as `le=300` while the spec
says 216, and `backend/lumasense_pipeline/config.py:27` restates the mode
variable names the spec projects. _What goes wrong:_ editing
`shared/spec/timepoints.json` regenerates every mirror, passes `--check`, passes
the whole test suite, and changes nothing about when a family is called back.

### Medium

| #   | Gap                                                                                                               | What goes wrong                                                                                                                                                                                                                      |
| --- | ----------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| M1  | `masked_names` conflates capability-masked with QC-absent features (`engineering.py:122`)                         | A child with every capability intact had 16–18 demonstrable behaviours reported as withheld. The schema says explicitly that collapsing these two states "would invite a re-record request for something a re-recording cannot fix". |
| M2  | `shared/typescript/src/masking.ts` is dead — 143 lines, no importer, no test                                      | Anyone auditing whether the browser honours capability masking will find it and conclude it does. Masking is entirely server-side, and unlike the recording rules this copy has no parity test.                                      |
| M3  | No follow-up schedule has a writer any client calls                                                               | `GET /follow-ups` and the dashboard's due/overdue counters stay at zero forever on a real deployment.                                                                                                                                |
| M4  | `POST /reports` enqueues nothing; `POST /reports/{id}/download-url` is unreachable                                | Requesting a report never causes it to be rendered. `pdf_available` stays false.                                                                                                                                                     |
| M5  | Push is a stub end to end, and the mobile app posts to a route that does not exist                                | Re-record requests — the mechanism for telling a family a recording was unusable — have no delivery path.                                                                                                                            |
| M6  | QC `parent_hints` are generated but no parent can read them (`media.py:679` excludes `PARENT`)                    | The text written to tell a family how to re-record is unreachable by any family.                                                                                                                                                     |
| M7  | Refresh tokens are issued and never exchanged by any client                                                       | A clinician's 30-minute token expires mid-assessment and drops them to the login screen.                                                                                                                                             |
| M8  | Login has no application-level rate limit, lockout or throttle                                                    | Argon2 verification is the only cost imposed on a guesser wherever nginx is not in front.                                                                                                                                            |
| M9  | The QC policy is duplicated, and the two copies disagree (`qc/runner.py` vs `mock/qc.py:39`)                      | Everything reviewed so far — demo data, the SLP workspace, the parent flow — was reviewed against mock's thresholds. Real mode will fail different recordings.                                                                       |
| M10 | `blocking_reason`'s "earlier stage did not complete" branch has never returned a value                            | This is the stated mechanism that stops stage 4 rendering a report after stage 3 declined, and a Celery chain of immutable signatures does not halt on its own.                                                                      |
| M11 | `probe_object` is documented as the pre-retry check and has no caller                                             | A recording removed by the retention job burns every retry attempt on an object that no longer exists — the exact behaviour the helper was written to prevent.                                                                       |
| M12 | `JobQueue.cancel` is declared, implemented three times and invoked never                                          | There is no way to stop a running analysis chain from anywhere in the product.                                                                                                                                                       |
| M13 | Strengths and areas-requiring-support are computed, digested and never rendered                                   | Two of the three clinical lists the build spec names are invisible on the report, and their thresholds are unratified placeholders.                                                                                                  |
| M14 | Seed coverage holes: 4 of 6 video statuses, only `stage=qc` jobs, only baseline sessions, only the m6 horizon     | The error state and every failed-job screen have no demo data, and the m12 half of the protocol has no row anywhere. `README.md:271` claims "videos in every status".                                                                |
| M15 | `make migrate` and `make seed` both point at paths that do not exist inside the API image                         | The documented commands for bringing up the self-hosted deployment fail immediately.                                                                                                                                                 |
| M16 | The append-only audit log and least-privilege role are documented as applied; no `GRANT`/`REVOKE` artefact exists | The audit trail is append-only by ORM convention and fully rewritable over SQL.                                                                                                                                                      |
| M17 | `/notifications` has no inbound link from any nav section or the bell popover                                     | A whole page's work is reachable only by typing the URL.                                                                                                                                                                             |
| M18 | Admin pages label every query failure "You do not have permission"                                                | A network failure tells an administrator they lack a permission they have.                                                                                                                                                           |
| M19 | The recording environment and must-capture checklists render as raw English with `lang="en"`                      | A Tamil-locale family is given the protocol's environment requirements in a language they may not read, on the screen that decides whether the recording passes QC.                                                                  |
| M20 | `/admin/audit` renders raw enum keys although a localised label exists for all 25 actions                         | An administrator in Tamil reads `identity_read` in English snake_case; the existing key-guard test is blind to this shape.                                                                                                           |
| M21 | Route-level role guards are missing where the nav is the only gate                                                | A researcher can fill the entire enrolment wizard before being refused, and is offered tabs whose every action 403s.                                                                                                                 |
| M22 | `docs/API.md` omits `GET /media/{key}` and `POST /reports/{id}/download-url`                                      | An endpoint that streams children's recordings to anyone holding a signed token appears in no reference document.                                                                                                                    |
| M23 | No test, lint or CI job compares any document to the code it describes                                            | This is the root cause of every documentation finding above. A twenty-line CI step diffing the route table against the OpenAPI export would have caught most of them.                                                                |
| M24 | `fitting.py` (402 lines) has no direct test coverage                                                              | Masking-aware standardisation, Platt calibration and threshold placement are validated only by aggregate assertions that would tolerate a substantial regression.                                                                    |
| M25 | The mobile uploader ignores `UploadTicket.upload_mode` and uses a build-time endpoint                             | A deployment answering `upload_mode='direct'` would still get a tus creation POST at a hardcoded address — failing late, on a parent's phone, after the recording is made.                                                           |
| M26 | `shared/dart/pubspec.yaml:22` declares Flutter assets in a package with no Flutter dependency                     | If those assets do not bundle, the parent app's entire clinical string catalogue is missing at runtime and CI reports green.                                                                                                         |
| M27 | Three of the six `masked_domain_flags` consumers and the whole-domain masking design are dead (H2/§2.7)           | `masked_by` is dead weight in the database and the report, and the "Not physically demonstrable" state never originates from the AI.                                                                                                 |

### Low

| #   | Gap                                                                                                                  | Note                                                                                                                                                    |
| --- | -------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| L1  | A researcher may fetch a report PDF (`ClinicalDep`) while `MediaDep` bars the same researcher from video             | Two boundaries drawn differently for two artefacts about the same child.                                                                                |
| L2  | Logout is audited as `AuditAction.LOGIN` with `detail={'event':'logout'}`                                            | An investigator filtering by action sees every logout as a login.                                                                                       |
| L3  | `routers/__init__.py` is stale — it omits `parent` and `media_files`                                                 | Works only because submodule import falls back; star imports and tooling reading `__all__` miss the two newest routers.                                 |
| L4  | `db/session.py:137 get_session()` is dead code whose docstring calls it "the FastAPI dependency"                     | A change made to the wrong one of two near-identical functions would be invisible.                                                                      |
| L5  | Vault key rotation has no re-encryption pass                                                                         | A rotation started today leaves rows on the retired key with no tool to migrate them and no way to detect which.                                        |
| L6  | `extract_audio` has no subprocess timeout while `probe` deliberately has one                                         | The same malformed file that `probe` refuses to hang on hangs a worker indefinitely at the audio stage.                                                 |
| L7  | Full GPU detection runs before QC can reject the recording                                                           | A portrait upload — decidable from `ffprobe` in milliseconds — costs a complete GPU pass first.                                                         |
| L8  | Six dead symbols in the pipeline, four in `lumasense_ml`, five in the frontend, several in the Dart mirror           | Each has a docstring naming a consumer that does not exist.                                                                                             |
| L9  | `real/objects.py:5` still states detection is "YOLOX via MMDetection, explicitly not Ultralytics" on licence grounds | Directly above a class that imports `ultralytics`. A licence audit would reach the opposite conclusion from the code.                                   |
| L10 | `docs/CLINICAL_DECISIONS.md:580` states 264 translatable keys; there are 271                                         | The only quantitative claim about localisation coverage, stale by seven, checked by nothing.                                                            |
| L11 | Four references to `ml/tune_calibration.py`, plus `Makefile:10`'s `PYTHONPATH` naming three absent directories       | The re-tune these instructions describe is the step that keeps reported confidence honest.                                                              |
| L12 | `NotificationBell` re-implements two query hooks with a hand-written cache key                                       | `queries.ts` states that keys are built by `keys`, never by hand, precisely because a key spelled two ways is how stale clinical data reaches a screen. |
| L13 | The "real" label on a result is a JSON field, not a verified fact                                                    | A demo bundle edited to say `real` produces results labelled real, and the disclaimer wording keys off that label.                                      |
| L14 | `TARGET_SCORE_SD` calibration evidence is partly self-referential                                                    | The held-out cohort's ground-truth overall level is generated by the same `ClinicalDecisionRule` the system is scored against.                          |
| L15 | `CameraBlock.notLandscape` is never thrown                                                                           | The landscape refusal the mobile camera module is built around does not exist, though both language catalogues carry the explanatory strings.           |
| L16 | `seed_demo_data._reset()` deletes every row in every table, not only seeded ones                                     | Run with `--reset` against a database holding real clinical rows, it destroys them. Nothing tests it.                                                   |

---

## 6. What this audit does not cover

**The `complete` column is not a verified column.** 24 of the original 105
`complete` verdicts were adversarially challenged and 20 failed. The remaining
~80 were not challenged for budget reasons, and the audit did not record which
four of the challenged set survived. **No individual `complete` row in §3 should
be treated as proven.** The 20 downgrades are all visible in §3 as rows marked
**†**; they are what challenging looks like, and they are a fair sample of what
would happen to the rest.

**Nothing was run that this audit was forbidden to run.** Specifically not run,
and therefore not verified by observation: Docker, docker compose, nginx, MinIO,
Redis, Celery, tusd, PostgreSQL, uvicorn, Flutter, Dart, and any GPU or video
pipeline. Every statement about those components is read from configuration and
source.

**No Dart or Flutter toolchain exists on this machine.** Every claim in §3.8 and
every claim about `shared/dart` rests on text inspection and on the CI job
existing. `flutter pub get` was not run after the path repair in `343ab17`, so
whether the mobile package now resolves is unverified.

**No real-mode dependency is installed.** `torch`, `cv2`, `mediapipe`,
`ultralytics`, `whisper`, `pyannote`, `numpy`, `sklearn`, `mord`, `shap`,
`celery`, `psycopg`, `minio` and `weasyprint` are all absent from `.venv`. Every
claim about how those libraries behave when called — the ByteTrack frame-rate
argument, the SixDRepNet crop contract, the L2CS architecture matching its
checkpoint — is a reading of the calling code, not an observation.

**CI history was not inspected.** The workflow file was read; no GitHub Actions
run was examined. Where this document says a job "has not run" it means the
preconditions in the repository make it impossible or the code it would exercise
has no coverage, not that a run log was checked.

**Clinical correctness is out of scope.** This audit asks whether the code does
what the repository says it does. It does not ask whether the thresholds,
scales, feature definitions or the overall-level rule are clinically right. That
question belongs to `docs/CLINICAL_DECISIONS.md` and its eighteen open questions,
several of which this audit shows are more urgent than they appear — question 12
and question 14 in particular, because the code paths they concern are dead.

**Performance, load, accessibility and penetration testing were not attempted.**

**One side effect was caused by this audit** and is disclosed in §2.5: a database
migration was applied to the hosted database named in `backend/.env`. It must be
verified before that database is treated as clean.

---

## 7. What this means

Read as a whole, the repository is a complete and unusually careful _design_ of a
clinical system, with a genuinely working mock implementation of about half of
it, and almost none of the real path executed.

The parts that are real: the clinical spec and its generated mirrors, the API's
route surface and role guards, the mock analysis provider, the profiling model
and its explanations, the four worker stages in isolation, the MSW fixture layer,
and the identity vault's encryption. Those are not thin — the guards match their
docstrings, the masking rule is genuinely per behaviour, and the overall level is
genuinely a pattern reading rather than an average.

The parts that are not: every line of real detection, the whole prognostic
product, PDF rendering, the deployment substrate, both parent recording clients,
and the database's own migration.

The distance between the two is not polish. It is the pipeline, the upload path,
the platform projects, the queue substrate and the schema — and none of it has
been executed once.
