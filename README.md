# LumaSense AI

**Development and Validation of an AI-Based Communication Detection, Profiling and
Prognostic System for Children with Multiple Disabilities**

Built for **NIEPMD** — National Institute for Empowerment of Persons with Multiple
Disabilities, Chennai, India.

> **Naming.** _LumaSense AI_ is the product name. The NIEPMD research protocol
> (`Talk Ahead`) refers to the same system as **MULCOM-AI**, and to its three AI
> layers as MULCOM DETECT / PROFILE / PREDICT; those map one-to-one onto
> **LumaSense Detect / Profile / Predict** here. Where the protocol fixes a literal
> token — the `MUL-` participant-code prefix, the `MULCOM_MODE` environment
> variable — that token is preserved or accepted as an alias, so protocol
> documents and this codebase stay interoperable. See
> [`docs/CLINICAL_DECISIONS.md`](docs/CLINICAL_DECISIONS.md).

> **Decision support — not a replacement for clinical assessment.**

---

## What the system does

Communication in children with multiple disabilities is often not expressed through
speech. It appears as eye gaze, reaching, pointing, gesture, vocalization, showing,
object exchange, social orientation, turn-taking and AAC use. At the same time, motor
or sensory limitations may prevent a child from _demonstrating_ a behaviour they are
fully capable of intending. A child with cerebral palsy may have clear communicative
intent and joint attention yet be unable to point.

LumaSense AI therefore separates three questions that are usually collapsed into one:

| Layer     | Question                                                 | Component                            |
| --------- | -------------------------------------------------------- | ------------------------------------ |
| Detection | _What happened in the video?_                            | **LumaSense Detect** (deep learning) |
| Profiling | _What does this pattern of behaviours indicate?_         | **LumaSense Profile** (ordinal ML)   |
| Prognosis | _What outcome is associated with this baseline pattern?_ | **LumaSense Predict** (ML)           |

Parents record five short standardized activities (~6–8 minutes total) in the mobile
app. The system detects observable behaviours, profiles them across six communication
domains, predicts development at 6 and 12 months, and presents all of it to a
speech–language pathologist as explainable decision support. **The SLP remains the
clinical decision-maker.**

---

## Architecture

```mermaid
flowchart TD
    subgraph P["Parent — Flutter app (apps/mobile)"]
        A1["A1 Response to Name<br/>~1 min"]
        A2["A2 Toy Presentation,<br/>Sharing and Joint Attention"]
        A3["A3 Requesting a<br/>Desired Object"]
        A4["A4 Social Play,<br/>Turn-Taking and Imitation"]
        A5["A5 Naturalistic<br/>Free Play"]
    end

    A1 & A2 & A3 & A4 & A5 -->|tus resumable upload| TUS[tusd sidecar]
    TUS --> S3[(MinIO<br/>encrypted object store)]
    TUS --> API

    subgraph BE["Backend — services/"]
        API["FastAPI /api/v1<br/>services/api"]
        WRK["Celery workers<br/>qc - detect - profile - report"]
        DB[(PostgreSQL 16)]
        RDS[(Redis)]
        API <--> DB
        API --> RDS --> WRK
        WRK --> DB
    end

    WRK -->|AnalysisProvider| QC{{"Automatic video QC<br/>video - child - environment - audio"}}
    QC -->|fail| RR["Status: Re-record requested<br/>FCM: Please record this activity again."]
    RR --> P
    QC -->|pass| DET

    subgraph DETECT["LumaSense Detect — pipeline/ (GPU)"]
        DET["gaze - pose - gesture<br/>objects - audio"]
        FEAT["Behavioural features, versioned JSON<br/>frequency - duration - latency<br/>consistency - sequence"]
        DET --> FEAT
    end

    CAP["Capability flags<br/>pointing - reaching - upper limb<br/>vision - hearing - AAC"]
    CLIN["Clinical baseline<br/>9 SLP variables"]
    SLP6["Six SLP domain ratings<br/>plus overall level"]

    FEAT --> MASK{{"Capability masking<br/>flag false = EXCLUDED, never scored 0"}}
    CAP --> MASK
    MASK --> PROF
    CLIN --> PROF

    subgraph MLL["ml/"]
        PROF["LumaSense Profile<br/>ordinal 0-3 per domain plus confidence<br/>overall level 1-5 plus uncertainty band"]
        PRED["LumaSense Predict<br/>P(improvement) at m6 / m12<br/>overall and per domain"]
    end

    SLP6 --> PRED
    PROF --> PRED
    PROF --> WEB
    PRED --> WEB

    subgraph WEBAPP["SLP web app — apps/web"]
        WEB["Workspace: Overview - Clinical - Ratings<br/>Videos - Profile - Prognosis - Report"]
        RPT["LumaSense AI Communication Report, PDF<br/>Suggested intervention priorities for SLP review"]
        WEB --> RPT
    end

    AUD[("Audit log - consent - identity vault<br/>retention and withdrawal")]
    API -.-> AUD
    WEB -.-> AUD
```

### Repository layout

```
lumasense-ai/
├── apps/
│   ├── mobile/          Flutter parent app — 5-activity guided recording
│   └── web/             Next.js 16 SLP application
├── services/
│   ├── api/             FastAPI  /api/v1
│   └── worker/          Celery: qc · detect · profile · report
├── pipeline/            LumaSense Detect — qc, gaze, pose, gesture, objects, audio, features
├── ml/                  LumaSense Profile + LumaSense Predict
├── packages/shared/     Section 2 enums & scales — defined once, generated to py/ts/dart
├── infra/               docker-compose, Dockerfiles, nginx, .env.example set
├── scripts/             seed_demo_data.py · download_models.sh · process_video.sh
└── docs/                WORKSPACE_SETUP · RUNBOOK · API · DATA_DICTIONARY · COMPLETENESS
```

---

## The clinical model

Single source of truth: [`packages/shared/spec`](packages/shared/spec) — defined
once as JSON, generated into Python, TypeScript and Dart by
[`packages/shared/codegen`](packages/shared/codegen), never hand-duplicated. CI
fails if a spec edit lands without regenerating its mirrors:

```bash
python packages/shared/codegen/generate.py
```

**Six communication domains** — fixed order, used identically everywhere:

1. Requesting / Proto-imperative communication
2. Sharing / Proto-declarative communication
3. Responding to Joint Attention (RJA)
4. Communicative Intentionality
5. Imitation / Symbolic Foundations
6. Social Engagement

**Domain rating scale** — SLP-entered _and_ AI-predicted, on the same scale:

| 0                                   | 1        | 2          | 3           |
| ----------------------------------- | -------- | ---------- | ----------- |
| Not observed / not yet demonstrated | Emerging | Developing | Established |

**Overall communication level** — ordinal 1–5, provisional labels:

| 1               | 2                        | 3                                  | 4                          | 5                             |
| --------------- | ------------------------ | ---------------------------------- | -------------------------- | ----------------------------- |
| Pre-intentional | Intentional pre-symbolic | Conventional gesture communication | Symbolic/AAC communication | Emerging spoken communication |

The overall level is **not** an average of the domain scores — an average would obscure
the clinically meaningful pattern. It is implemented as an ordinal classifier with a
pluggable clinical decision-rule alternative.

**Participant groups:** G1 = ID + Cerebral Palsy · G2 = ID + Autism Spectrum Disorder ·
G3 = ID + Speech/Language Developmental Delay.

**Timepoints:** `baseline` → `m6` → `m12`. At m6 and m12 the SLP re-enters the six
domain ratings and the overall level; this is the ground truth for the prognostic models.

### Motor and sensory safeguards (non-negotiable)

Six capability flags — `pointing_possible`, `reaching_possible`,
`upper_limb_restricted`, `vision_adequate`, `hearing_adequate`, `uses_aac` — let the
system distinguish _"behaviour absent"_ from _"behaviour cannot be physically
demonstrated."_

> A behaviour whose capability flag is false is **masked**: excluded from features and
> from profiling, **never scored zero**. The UI shows **"Not physically demonstrable"**
> and never implies absent communication. Mock mode respects this rule too.

### Fixed clinical wording

- Every AI output screen, report and PDF carries, verbatim:
  **"Decision support — not a replacement for clinical assessment."**
- Intervention priorities are titled, verbatim:
  **"Suggested intervention priorities for SLP review"** — never _"the AI recommends
  treatment X"_.

---

## Mock mode — the whole system runs on a CPU-only laptop

A global switch `LUMASENSE_MODE=mock|real` sits behind an `AnalysisProvider` interface, so
switching modes changes **no calling code**. The protocol's original name for this
switch, `MULCOM_MODE=mock|real`, is accepted as a legacy alias.

|                                                                 | `mock`                                                              | `real`                               |
| --------------------------------------------------------------- | ------------------------------------------------------------------- | ------------------------------------ |
| AI components                                                   | deterministic, realistic fixtures                                   | full GPU pipeline                    |
| Heavy imports (`torch`, `cv2`, `mediapipe`, `mmdet`, `whisper`) | never executed — all lazy                                           | loaded on demand                     |
| Hardware                                                        | any CPU-only machine                                                | workspace PC, NVIDIA GPU ≥ 8 GB VRAM |
| End-to-end path                                                 | app → upload → pipeline → profile → prediction → report → dashboard | identical                            |

The frontend mirrors this with `NEXT_PUBLIC_API_MODE=mock|real` and MSW fixtures for
every endpoint — happy paths **and** edge states: QC failed, processing, re-record
requested, withdrawn participant, low-confidence prediction, empty states.

---

## Where things run

This repository is **written** on an 8 GB integrated-graphics laptop and **executed** on
an Ubuntu 22.04+ workspace PC (32 GB RAM, NVIDIA GPU ≥ 8 GB VRAM). Everything is
therefore runnable-from-files: pinned dependencies everywhere, a Dockerfile per service,
one root `docker-compose.yml`, `.env.example` for every service, Alembic migrations that
build the schema from empty, and a seed script covering every screen and status.

| Runs on the dev laptop                        | Runs on the workspace PC only              |
| --------------------------------------------- | ------------------------------------------ |
| `npm run dev` for `apps/web` (MSW mock mode)  | Docker, PostgreSQL, Redis, Celery, FastAPI |
| Linters and formatters                        | The AI/video pipeline and model weights    |
| Pure-logic unit tests (no DB, GPU or network) | Android emulator and `flutter build apk`   |

```bash
make help
```

`make lint` runs ruff, black, mypy, prettier, eslint and tsc. `make test` runs the
laptop-safe tests in mock mode. `make web-dev` starts the SLP web app against MSW
fixtures. Every target is labelled `[laptop]` or `[workspace]`.

Full first-run instructions for the workspace PC land in `docs/WORKSPACE_SETUP.md` (P12).

---

## Privacy and ethics

Government institute, DPDP Act context.

- Versioned informed-consent capture, with the consent text snapshot stored per participant.
- Pseudonymization: `participant_code` (e.g. `MUL-0001`) everywhere; identity data lives in
  a separate restricted `identity_vault` table, admin-only, and **every read is audit-logged**.
- Encrypted storage; signed, expiring URLs for media playback.
- Role-based access: `parent | slp | researcher | admin`.
- Audit log of every video access, report view, identity read, consent change and rating edit.
- Withdrawal workflow: soft-delete plus a scheduled purge; configurable retention period.
- The mobile app ships **no analytics or tracking SDKs** — these are children's data.

---

## Build plan

Each phase is one conventional commit, reviewed before the next begins.

† P2–P5 are **deferred, not dropped**. They all depend on the database, and the
choice of database is still open (see
[`docs/CLINICAL_DECISIONS.md`](docs/CLINICAL_DECISIONS.md)). P6 and P7 depend only
on `packages/shared`, so they were built first; nothing about them changes
whichever way that decision goes.

| Phase   | Scope                                                                                                                                                       | Status  |
| ------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | ------- |
| **P0**  | Scaffold: monorepo, tooling (ruff, black, mypy, eslint, prettier, dart analyze), strict configs, `.gitignore`, CI (lint + laptop-safe tests), this README   | ✅ done |
| **P1**  | `packages/shared`: clinical constants/enums single-source + generation into py/ts/dart; Pydantic schema set; feature-schema v1                              | ✅ done |
| **P2**  | Database: full Alembic migration set; `seed_demo_data.py` — 2 SLPs, 1 researcher, 1 admin, 3 parents, 12 participants across G1–G3, videos in every status  | ✅ done |
| **P3**  | API core: auth, users, participants, identity vault, consent, audit middleware, health                                                                      | ✅ done |
| **P4**  | API clinical: baselines, ratings, overall levels, follow-up logic, notifications                                                                            | ✅ done |
| **P5**  | API media + jobs: tus, videos, MinIO, signed playback, Celery chain skeleton, job status, FCM sender stub                                                   | ✅ done |
| **P6**  | `pipeline/`: complete real implementations (never executed here) + complete mock provider + `download_models.sh` + mock-mode tests                          | ✅ done |
| **P7**  | `ml/`: capability-masked feature engineering, ordinal PROFILE, PREDICT, SHAP + MAPIE, synthetic generator, pre-fit demo artifacts, train/evaluate scripts   | ✅ done |
| **P8**  | `apps/web` foundation: shell, auth, i18n, MSW fixtures for every endpoint incl. edge states, OpenAPI-generated client                                       | ✅ done |
| **P9**  | `apps/web` clinical: dashboard, participants list, new-participant wizard, workspace Overview/Clinical/Ratings, follow-ups                                  | ✅ done |
| **P10** | `apps/web` media + AI + admin: Videos/Profile/Prognosis/Report tabs, uploads page, notifications, admin pages                                               | ✅ done |
| P11     | `apps/mobile`: all screens, camera enforcement, on-device checks, tus client with offline queue, FCM, EN/TA, Dart API client                                | ⬜      |
| P12     | `infra/` + `docs/`: Dockerfiles, docker-compose with healthchecks and GPU worker, nginx, `.env.example` set, WORKSPACE_SETUP, RUNBOOK, API, DATA_DICTIONARY | ⬜      |
| P13     | Final audit: verify every rule, table, endpoint, page and screen exists → `docs/COMPLETENESS.md`, with any deviation listed explicitly                      | ⬜      |

---

## Technology choices

| Layer    | Stack                                                                                                                                                        |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Mobile   | Flutter · MediaPipe tasks (on-device checks) · tus · `flutter_secure_storage` · FCM · EN/TA                                                                  |
| Web      | Next.js 16 App Router · TypeScript strict · Tailwind · shadcn/ui · Recharts · react-hook-form + zod · TanStack Query · MSW · next-intl                       |
| Backend  | Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2 · Alembic · PostgreSQL 16 · Redis · Celery · MinIO · tusd · JWT · WeasyPrint                              |
| Pipeline | PyTorch · OpenCV · FFmpeg · MediaPipe Pose/Hands/Face Mesh · SixDRepNet · L2CS-Net · **YOLOX via MMDetection** · ByteTrack · Whisper · Silero VAD · pyannote |
| ML       | scikit-learn · XGBoost · LightGBM · mord · SHAP · MAPIE · pandas · MLflow · DVC-ready                                                                        |

> Object detection uses **YOLOX via MMDetection**, not Ultralytics YOLOv8 — the AGPL
> licence is incompatible with this deployment. Licences across the stack are vetted;
> substitutions need explicit approval.

---

## Data handling in this repository

This repository contains **no participant data and no model weights**. Videos, audio,
identity data and trained weights are never committed — see `.gitignore` and the
`secrets-scan` CI job, which fails the build if a `.env` file or a weight file is ever
staged. Model weights are fetched on the workspace PC by `scripts/download_models.sh`
with sha256 verification.
