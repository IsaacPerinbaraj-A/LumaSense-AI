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
| `GET`  | `/participants/{code}/sessions`   | clinical           |
| `POST` | `/participants/{code}/sessions`   | slp, admin, parent |
| `POST` | `/sessions/{session_id}/uploads`  | media              |
| `POST` | `/videos/{video_id}/playback-url` | media              |
| `GET`  | `/videos/{video_id}/qc`           | clinical           |
| `POST` | `/videos/{video_id}/rerecord`     | slp, admin         |
| `POST` | `/videos/{video_id}/analyse`      | slp, admin         |
| `GET`  | `/videos/{video_id}/jobs`         | clinical           |
| `POST` | `/internal/tus-hook`              | sidecar only       |

**The API never touches video bytes.** `POST /sessions/{id}/uploads` returns a
tus endpoint and the metadata to send; the phone uploads to the sidecar, which
writes to object storage and calls the internal hook. `/internal/tus-hook` is
authenticated by a shared secret and is blocked at the proxy.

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

`apps/web/src/lib/api/parity.ts` binds the hand-written client types to the
generated OpenAPI types at compile time, so a mock that drifts from the real API
fails the build rather than a demo.
