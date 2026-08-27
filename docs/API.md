# API reference

The authoritative, machine-readable contract is the OpenAPI document the service
serves at `/api/v1/openapi.json`, and CI fails if the checked-in export drifts
from it. This document is the orientation you read first: what the shapes mean,
which roles reach what, and the conventions that are not obvious from a schema.

Base path: `/api/v1`

---

## Authentication

Bearer tokens. Sign in, then send the access token on every request:

```
Authorization: Bearer <access_token>
```

| Endpoint              | What it does                                                   |
| --------------------- | -------------------------------------------------------------- |
| `POST /auth/login`    | Exchange email and password for an access and a refresh token. |
| `POST /auth/refresh`  | Exchange a refresh token for a new access token.               |
| `POST /auth/logout`   | Revoke the current session.                                    |
| `GET /auth/me`        | The signed-in user and their role.                             |
| `POST /auth/password` | Change your own password.                                      |

`POST /auth/login` is rate-limited at the proxy (`infra/nginx.conf`) as well as
in the application. A failed sign-in is written to the audit log **before** the
401 is raised, in its own commit — otherwise the rollback would discard the
record of the attempt.

---

## Roles

Four, and they are not a hierarchy of "more access". A researcher can read more
participants than a parent and is deliberately denied things a parent has.

| Role         | Reaches                                                                                                  |
| ------------ | -------------------------------------------------------------------------------------------------------- |
| `parent`     | Their own child's sessions and uploads. Nothing clinical.                                                |
| `slp`        | Clinical work: participants, ratings, results, reports, video.                                           |
| `researcher` | De-identified clinical data. **Never** video, **never** the identity vault, and cannot trigger analysis. |
| `admin`      | User administration, the audit log, retention, and the identity vault.                                   |

The identity vault is the sharpest edge. `GET /participants/{code}/identity`
returns a decrypted name and is restricted to `admin`; every read is audited,
and a `slp` requesting it receives 403 rather than a redacted body — a redacted
body would tell them the record exists.

---

## Response conventions

**Errors** are a single envelope, everywhere:

```json
{ "detail": "participant_not_found", "code": null }
```

`detail` is a machine code, not a sentence, and is stable. The user-facing text
is the client's, drawn from the reviewed catalogue — the API never sends
clinical wording it composed itself.

**Pagination** wraps list endpoints:

```json
{ "items": [], "total": 0, "page": 1, "page_size": 50 }
```

**A masked or unrated value is never a number.** Wherever a domain rating
appears, `rating` may be `null`, and then `unrated_reason` says which of two
different clinical facts applies:

| `unrated_reason`        | Meaning                                                | What a clinician does                |
| ----------------------- | ------------------------------------------------------ | ------------------------------------ |
| `masked`                | The child cannot physically demonstrate the behaviour. | Nothing. This is not a gap to close. |
| `insufficient_evidence` | Not enough usable recording yet.                       | Record the activity again.           |

Exactly one of `rating` and `unrated_reason` is set. The database enforces it
with a check constraint, so a client can rely on it.

---

## Endpoints

### Participants

| Method | Path                                    | Role       |
| ------ | --------------------------------------- | ---------- |
| `GET`  | `/participants`                         | clinical   |
| `POST` | `/participants`                         | slp, admin |
| `GET`  | `/participants/{code}`                  | clinical   |
| `POST` | `/participants/{code}/consent`          | slp, admin |
| `POST` | `/participants/{code}/consent/withdraw` | slp, admin |
| `POST` | `/participants/{code}/withdraw`         | slp, admin |

### Guardians

| Method | Path           | Role       |
| ------ | -------------- | ---------- |
| `GET`  | `/me/children` | **parent** |

Staff reach participants through `/participants`. This route is for guardians
and admits nobody else, so that "my children" has exactly one meaning. An
administrator is a guardian of nobody, and a route that answered them with an
empty list would read as a fault rather than as a question they should not be
asking; a non-parent receives 403.

The body is a bare array, not the pagination envelope: a household has a handful
of children. The set it draws on is the same one `assert_may_reach_participant`
checks a single participant against, so the list and the per-child guard cannot
drift apart.

Each entry carries the family's own logistics and a code they already know from
paper records. Nothing clinical crosses this boundary — no rating, no profile,
no prognosis, no report. A guardian adds footage and hears the result from a
clinician.

| Field                    | Meaning                                                               |
| ------------------------ | --------------------------------------------------------------------- |
| `participant_code`       | The code NIEPMD uses for this child on paper.                         |
| `relationship_to_child`  | As recorded on the guardian link. May be `null`.                      |
| `has_open_session`       | Whether there is anything to record right now.                        |
| `open_session_id`        | The session to reserve uploads against, or `null`.                    |
| `open_session_timepoint` | `baseline`, `m6` or `m12`, or `null`.                                 |
| `activities_recorded`    | Distinct activities in the open session whose **bytes have arrived**. |
| `activities_total`       | How many activities the protocol has, from the shared catalogue.      |
| `rerecord_requested`     | Across every session this child has, not only the open one.           |
| `withdrawn`              | Consent has been withdrawn; no further recording is collected.        |

`activities_recorded` counts distinct activities, because a re-recorded activity
is a second row for the same slot, and it counts only rows whose bytes actually
landed. A slot reserved and abandoned has no footage in it, and counting it would
tell a family they had finished a session they never uploaded.

`activities_total` comes from the catalogue rather than from a literal. It is
five today; a protocol that gained a sixth activity would move this number
without a code change.

**"Open" is inferred, not stored.** The open session is the child's most recent
`RecordingSession` by session date — creation time breaks a same-day tie — and it
counts as open while any activity is still missing a recording or any recording
has been asked for again. `RecordingSession` has no closing timestamp and nothing
in the API writes one. See `docs/CLINICAL_DECISIONS.md` §2.21.

**A withdrawn child still appears**, with `withdrawn` true, `has_open_session`
false and no open session id, whatever the session's own state says. A family
whose consent has been withdrawn needs to see why the app will not let them
record; a child who silently vanished from the list would read as a fault in the
app and prompt a phone call to the clinic.

### Capability masking

| Method | Path                                       | Role     |
| ------ | ------------------------------------------ | -------- |
| `GET`  | `/participants/{code}/masking`             | clinical |
| `GET`  | `/participants/{code}/masking/explanation` | clinical |

The explanation endpoint returns, per domain, which capability flags withheld
which behaviours and the reviewed wording for each. It exists so the workspace
can show a clinician _why_ something is unrated rather than only _that_ it is.

### Clinical ratings

| Method | Path                                             | Role       |
| ------ | ------------------------------------------------ | ---------- |
| `GET`  | `/participants/{code}/ratings`                   | clinical   |
| `PUT`  | `/participants/{code}/ratings/{timepoint}`       | slp, admin |
| `PUT`  | `/participants/{code}/overall-level/{timepoint}` | slp, admin |

Ratings are submitted for all six domains at once, in canonical order. A partial
set is rejected: a profile assembled from a half-filled form is not a shorter
profile, it is a misleading one.

The overall communication level (1–5) is submitted separately and is **not** an
average of the six domain ratings. It is a clinical judgement.

### Sessions, uploads and video

| Method | Path                              | Role               |
| ------ | --------------------------------- | ------------------ |
| `GET`  | `/participants/{code}/sessions`   | clinical, parent   |
| `POST` | `/participants/{code}/sessions`   | slp, admin         |
| `POST` | `/sessions/{session_id}/uploads`  | slp, admin, parent |
| `PUT`  | `/uploads/{video_id}/content`     | slp, admin, parent |
| `POST` | `/videos/{video_id}/playback-url` | media              |
| `GET`  | `/videos/{video_id}/qc`           | clinical           |
| `POST` | `/videos/{video_id}/rerecord`     | slp, admin         |
| `POST` | `/videos/{video_id}/analyse`      | slp, admin         |
| `GET`  | `/videos/{video_id}/jobs`         | clinical           |
| `POST` | `/internal/tus-hook`              | sidecar only       |

Where a parent reaches one of these routes at all, it is for their own child
only. A child who is not theirs answers **404** — never 403, which would confirm
the record exists.

**A parent cannot open a session.** `POST /participants/{code}/sessions` is
slp and admin: a session carries a timepoint, which is a study-protocol fact
rather than a household one. Until the clinic opens one there is nothing for a
family to record against, and that is the intended behaviour rather than a gap.

**Where video bytes go depends on the deployment _and on the client_.**
`POST /sessions/{id}/uploads` creates the row and reserves the object key before
any bytes move, so a completed upload always has somewhere to land and an
abandoned one leaves a visible row rather than a silent gap. It returns where to
send the bytes and, in `upload_mode`, which protocol that endpoint speaks:

| `upload_mode` | `upload_endpoint`                                       | Who takes the bytes                                                                                                        |
| ------------- | ------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| `tus`         | `LUMASENSE_TUS_ENDPOINT`                                | The tusd sidecar, which resumes a dropped connection instead of restarting a 90 MB transfer, then calls the internal hook. |
| `direct`      | `/uploads/{video_id}/content`, relative to the API base | This service.                                                                                                              |

`upload_mode` exists because a client left to infer the protocol from a URL fails
late — a tus creation request sent to a plain `PUT` route, or 90 MB pushed in one
shot at a sidecar expecting resumable chunks. Both fail on a parent's phone,
after the recording is made.

**Which one a caller gets is a request parameter, not a server guess.**

| Parameter   | Values            | Default |
| ----------- | ----------------- | ------- |
| `transport` | `tus` \| `direct` | `tus`   |

| `transport` | `LUMASENSE_TUS_ENDPOINT` set | Result   |
| ----------- | ---------------------------- | -------- |
| `tus`       | yes                          | `tus`    |
| `tus`       | no                           | `direct` |
| `direct`    | either                       | `direct` |

The default keeps the mobile app unchanged: it speaks tus and asks for nothing.
**The web recorder always sends `transport=direct`**, because a browser ships no
tus implementation and the server cannot infer a client's capability from its own
configuration. The NIEPMD deployment runs tusd for the mobile app and serves the
web app from the same stack, so a ticket chosen by configuration alone came back
`tus` to a browser that could not upload a single byte.

The direct endpoint is **relative to the API base**: no scheme, no `/api/v1`
prefix. The same value has to work behind nginx, against the dev server and under
MSW, none of which share an absolute origin, and an absolute URL would need a
second base-URL setting to be right in all three.

`/internal/tus-hook` is authenticated by a shared secret and is blocked at the
proxy.

#### `PUT /uploads/{video_id}/content`

The direct route, for a deployment with no tusd sidecar and for a client that
does not speak tus. The recording is the raw request body; what the client
measured travels as query parameters.

| Parameter    | Type                   | Stored as                        |
| ------------ | ---------------------- | -------------------------------- |
| `duration_s` | float, `> 0`           | `duration_s`                     |
| `width`      | int, `> 0`             | `resolution`, e.g. `"1920x1080"` |
| `height`     | int, `> 0`             | `resolution`                     |
| `fps`        | float, `> 0`, optional | `fps`, or NULL if omitted        |

`Content-Type` must be `video/mp4` or `video/webm`. A codec parameter is accepted
and ignored — `video/webm;codecs=vp9,opus` is what a browser's `MediaRecorder`
sends, and exact matching would reject the web recorder.

The measurements are recorded as **what the client thought it captured** and are
never the basis for accepting or rejecting a recording. The pipeline's quality
control is the authority; these values exist so a clinician can see what the
device reported.

**`fps` is optional, and an unmeasured frame rate stays NULL.** A browser cannot
always read one back off a `MediaRecorder` stream. Sending the protocol's target
frame rate in its place would write the number the recording was _asked_ for into
the clinical record as though it had been measured — the same distinction the
system draws between `masked` and `insufficient_evidence`, and `fps` is nullable
on the column and in `VideoSummary` precisely so it can be left unanswered.

**The stored key's suffix comes from the bytes, not from the reservation.**
`POST /sessions/{id}/uploads` mints the key before the client has chosen a
container, so it can only guess `.mp4`. This route rewrites `object_key` from the
accepted media type when the bytes land — `.webm` for `video/webm`. The suffix
decides the `Content-Type` a stored recording is served under, and playback sends
`X-Content-Type-Options: nosniff`, so a WebM filed as `.mp4` reaches a clinician
as an unplayable `video/mp4`.

The body is streamed to a temporary file a chunk at a time and hashed on the way
through, never held in memory whole. The size cap is applied to the running total
rather than to a trusted `Content-Length`, so a caller cannot spend disk it has
already been denied. `LUMASENSE_MAX_UPLOAD_BYTES` sets the cap — 512 MiB by
default, against a recording of around 90 MB. The temporary file is removed on
every path, including each refusal.

On success the route writes exactly the columns the tus hook writes —
`size_bytes`, `checksum_sha256`, `duration_s`, `resolution`, `fps`,
`uploaded_at`, and `status = qc_pending` — and returns the `VideoSummary` with 200. A recording must look identical afterwards whichever route carried it, or
every consumer downstream needs to know which one was used.

| Status | `detail`                 | When                                                                                                       |
| ------ | ------------------------ | ---------------------------------------------------------------------------------------------------------- |
| 400    | `empty_upload`           | The body carried no bytes.                                                                                 |
| 404    | `video_not_found`        | Unknown id, malformed id, or a parent who is not this child's guardian — one answer for all three.         |
| 409    | `participant_withdrawn`  | Consent has been withdrawn.                                                                                |
| 409    | `video_already_uploaded` | Bytes have already arrived in this slot. Never silently overwritten.                                       |
| 413    | `upload_too_large`       | Over the cap. The slot stays fillable, so a shorter retake succeeds.                                       |
| 415    | `unsupported_media_type` | Not `video/mp4` or `video/webm`. Checked before any database round trip, and discloses nothing either way. |
| 422    | validation               | A measurement that cannot be true — duration, frame rate, width or height at or below zero.                |

**Nothing about an upload reaches the audit log.** The audit vocabulary is
generated from `shared/spec`, and adding an action there regenerates nine
artefacts and moves `SPEC_DIGEST`. Whether a guardian's upload should be audited
is an open question for NIEPMD — `docs/CLINICAL_DECISIONS.md` §2.21 — not one to
settle by widening the vocabulary.

**An upload does not start analysis.** The recording sits at `qc_pending` until a
clinician requests the chain with `POST /videos/{id}/analyse`.

**A playback URL is a POST, not a GET**, and is never stored on a row. It has
side effects — it mints a credential and writes an audit entry — and a GET would
be cached, prefetched, and left in browser history as a working link to a child.

### Results

| Method | Path                         | Role       |
| ------ | ---------------------------- | ---------- |
| `GET`  | `/results/profile/{code}`    | clinical   |
| `GET`  | `/results/prediction/{code}` | clinical   |
| `GET`  | `/reports`                   | clinical   |
| `POST` | `/reports`                   | slp, admin |

`GET /results/profile/{code}` returns **409** when no profile exists yet, not
404 and not an empty profile. The participant is real; the result is not ready.
A client must render an empty state, never a zeroed one.

Predictions return one result per horizon (`m6`, `m12`). A domain already at the
top of the scale is reported `at_ceiling` rather than as a low probability of
improvement — there is nowhere left to improve to, which is not the same as a
poor prognosis.

Requesting a report returns **202**: the row is created, and the worker renders
the PDF when a profile exists. `pdf_available` on the summary says whether it is
ready.

### Follow-ups, dashboard and notifications

| Method | Path                                                   | Role       |
| ------ | ------------------------------------------------------ | ---------- |
| `GET`  | `/dashboard`                                           | clinical   |
| `GET`  | `/follow-ups`                                          | clinical   |
| `POST` | `/participants/{code}/follow-ups`                      | slp, admin |
| `POST` | `/participants/{code}/follow-ups/{timepoint}/complete` | slp, admin |
| `GET`  | `/notifications`                                       | any        |
| `POST` | `/notifications/{id}/read`                             | any        |
| `POST` | `/notifications/read-all`                              | any        |

Follow-up windows are anchored to the **baseline recording session**, not to
enrolment. The tolerance is provisional — `docs/CLINICAL_DECISIONS.md` §2.16.

### Identity vault

| Method | Path                            | Role           |
| ------ | ------------------------------- | -------------- |
| `GET`  | `/participants/{code}/identity` | **admin only** |
| `PUT`  | `/participants/{code}/identity` | **admin only** |

Direct identifiers are encrypted with Fernet before they reach the database; the
hosted database holds ciphertext only. Every read is audited. See
`docs/SECURITY_NOTES.md`.

### Administration

| Method  | Path                     | Role  |
| ------- | ------------------------ | ----- |
| `GET`   | `/admin/users`           | admin |
| `POST`  | `/admin/users`           | admin |
| `PATCH` | `/admin/users/{user_id}` | admin |
| `GET`   | `/admin/audit`           | admin |
| `GET`   | `/admin/retention`       | admin |

### Health

| Method | Path            | Auth |
| ------ | --------------- | ---- |
| `GET`  | `/health`       | none |
| `GET`  | `/health/ready` | none |

`/health` does not touch the database and is what a liveness probe should use.
`/health/ready` does, and is what to curl when diagnosing a connection problem.

---

## Mock mode

`NEXT_PUBLIC_API_MODE=mock` makes the web app serve every endpoint from MSW
fixtures — no backend, no database, no Docker. The fixtures cover the edge states
that matter clinically and are easy to forget: a masked domain, a domain at
ceiling, insufficient evidence, a failed quality check, a participant with no
profile yet.

`frontend/src/lib/api/parity.ts` binds the hand-written client types to the
generated OpenAPI types at compile time, so a mock that drifts from the real API
fails the build rather than a demo.
