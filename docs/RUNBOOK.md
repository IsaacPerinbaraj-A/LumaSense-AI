# Runbook

What to do when something is wrong. Written for whoever is on the workspace PC
at the time, which may not be whoever built the system.

First-time installation is `docs/WORKSPACE_SETUP.md`. This document assumes the
stack has run before.

All commands run from the repository root.

---

## Everyday operations

**See what is running**

```bash
docker compose -f infra/docker-compose.yml ps
```

**Follow one service's logs**

```bash
docker compose -f infra/docker-compose.yml logs -f --tail=200 api
```

**Restart one service**

```bash
docker compose -f infra/docker-compose.yml restart worker-gpu
```

**Apply a code change**

```bash
docker compose -f infra/docker-compose.yml up -d --build api worker-cpu worker-gpu
```

**Apply a database migration**

```bash
docker compose -f infra/docker-compose.yml run --rm api alembic -c backend/alembic.ini upgrade head
```

**Stop everything, keeping data**

```bash
docker compose -f infra/docker-compose.yml down
```

> `docker compose down -v` deletes the MinIO volume, and with it every recording
> that has not been purged by retention. There is no undo. It is never the right
> command on a machine holding participant data.

---

## How a parent records at home

The whole loop, in the order it happens, so "the family says nothing is showing
up" can be traced to a step instead of guessed at.

**1. The clinic opens the session.** A parent cannot: a session carries a
timepoint, and that is a protocol fact rather than a household one
(`docs/CLINICAL_DECISIONS.md` §2.21). Neither app has a control for it, so it is
an API call with an SLP's or administrator's token:

```bash
curl -sS -X POST https://<host>/api/v1/participants/MUL-0001/sessions \
  -H "Authorization: Bearer $SLP_TOKEN" -H 'Content-Type: application/json' \
  -d '{"timepoint":"baseline","uploaded_via":"mobile"}'
```

`timepoint` is `baseline`, `m6` or `m12`. Opening one at the wrong timepoint is
the mistake worth being careful about: nothing about it looks wrong afterwards,
and it is what the follow-up windows are anchored to.

**2. The parent signs in.** The account is created by an administrator
(`POST /admin/users`, role `parent`). The link between that account and the child
is a `participant_guardians` row, and **no route writes one** — the seed script
creates them for demo data. A family whose link is missing signs in successfully
and sees an empty list, so check the link before anything else.

**3. The app asks what is owed.** `GET /me/children` answers for the signed-in
guardian only, one entry per child: the participant code, whether a session is
open, how many activities have been recorded out of how many the protocol has,
how many re-records are outstanding, and whether the child has withdrawn.

**4. Five activities, in any order, over as many sittings as it takes.** For each
one the app reserves a slot first — `POST /sessions/{id}/uploads?activity=a1` —
and the reply says where the bytes go and which protocol that endpoint speaks:
the tus sidecar where one is deployed, otherwise
`PUT /uploads/{video_id}/content` on the API itself. On-device checks run before
either, against the same thresholds in both apps; the phone also checks that the
child's face is visible, and a browser cannot (§2.21).

**5. After the bytes land.** The row gets its size, checksum and the client's
measurements, and moves to `qc_pending`. **Nothing runs by itself from here** —
an SLP requests the chain with `POST /videos/{id}/analyse`, and it runs
`qc → detect → profile → report_refresh`. If quality control fails, the recording
becomes `qc_failed`, a re-record is requested with the verbatim message, a
notification row is written for every guardian, and a push nudge carrying no
clinical content is sent. The activity reappears on the family's list.

### When a family says it is not working

| What they report                                 | Where to look                                                                                                                                                                                    |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| "There are no children in the app"               | The `participant_guardians` link, not the account. Signing in worked, so the account is fine.                                                                                                    |
| "It says there is nothing to record"             | No session is open. Step 1 has not been done, or every activity is recorded with no re-record outstanding.                                                                                       |
| "It will not let me record at all"               | The child has withdrawn. They stay on the list with `withdrawn` set, so the family can see why.                                                                                                  |
| The upload is refused instantly, before it moves | 415: the device produced something other than MP4 or WebM. 409: bytes already arrived in that slot, and they are never overwritten.                                                              |
| The upload is refused after a moment, as 413     | nginx, not the API. `infra/nginx.conf` sets `client_max_body_size 0` on `/files/` only, so `/api/v1/` keeps nginx's 1 MB default and a direct upload never reaches `LUMASENSE_MAX_UPLOAD_BYTES`. |
| The recording is listed but stays `uploaded`     | The tus hook never arrived — see the sidecar symptom below.                                                                                                                                      |
| "I sent it and nothing happened"                 | Expected. Analysis is requested by a clinician; an upload does not start it.                                                                                                                     |
| Everything is recorded but it still asks for one | `rerecord_requested` is set on the failed row and never cleared, so a child who was ever asked to re-record keeps an open session. §2.21, question 18.                                           |

---

## Symptoms

### The web app loads but every request fails

Check the API is healthy and reachable through the proxy:

```bash
docker compose -f infra/docker-compose.yml exec nginx wget -qO- http://api:8000/api/v1/health
```

- **Works here, fails in the browser** — the app was built pointing somewhere
  else. `NEXT_PUBLIC_*` values are inlined at build time, not read at runtime,
  so a wrong `NEXT_PUBLIC_API_BASE_URL` needs a rebuild, not a restart:
  `docker compose -f infra/docker-compose.yml up -d --build web`.
- **Fails here too** — the API is down. Read its logs.

### The API is unhealthy

`/health` does not touch the database; `/health/ready` does. Ask the one that
distinguishes them:

```bash
docker compose -f infra/docker-compose.yml exec api python -c "import urllib.request,json; print(json.load(urllib.request.urlopen('http://localhost:8000/api/v1/health/ready')))"
```

Common causes, in the order they actually occur:

| What you see                                     | Cause                                                                                                                                                                                          |
| ------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `DuplicatePreparedStatementError`                | Something reached the database without the pooler workarounds. The engine sets them centrally in `backend/lumasense_api/db/session.py`; a script that built its own engine will not have them. |
| Connection refused / timeout                     | The hosted database is paused or the network is down. Check the provider's dashboard before anything else.                                                                                     |
| `relation "..." does not exist`                  | Migrations have not been applied to this database.                                                                                                                                             |
| `ConfigError: LUMASENSE_DATABASE_URL is not set` | `infra/.env` is missing or was not read. Compose reads it from `infra/`, not from the repository root.                                                                                         |

### A recording uploaded but nothing happened

The chain is `qc → detect → profile → report_refresh`. Find where it stopped:

```bash
docker compose -f infra/docker-compose.yml logs --tail=200 worker-gpu worker-cpu
```

Then read the job rows for that video through the API (`GET
/api/v1/videos/{id}/jobs`). Each stage records its own outcome, and the `error`
column carries the reason — including for a stage that correctly declined to
run.

| Job status                                  | Meaning                                                                                                                            |
| ------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| `queued` and staying there                  | No worker is consuming that queue. Quality control and detection are on `lumasense.gpu`; profiling and reports on `lumasense.cpu`. |
| `cancelled`, `quality_control_failed`       | Working as intended. The recording failed quality control and the family has been asked to record again.                           |
| `cancelled`, `waiting_for_other_activities` | Working as intended. Profiling waits until every recording in the session is finished.                                             |
| `failed`                                    | Read `error`. It is deliberately non-clinical; the traceback is in the worker log.                                                 |

### The upload sidecar accepts a file but the video stays `uploaded`

The post-finish hook did not reach the API. Check:

```bash
docker compose -f infra/docker-compose.yml logs --tail=100 tusd
```

- `401` — `LUMASENSE_TUS_HOOK_SECRET` differs between the `api` and `tusd`
  services. Both read it from `infra/.env`; a partial restart after editing that
  file leaves them disagreeing. Restart both.
- `upload carried no video_id` — the mobile app did not send the metadata the
  API issued with the upload URL.

### The GPU worker will not start

```bash
docker run --rm --gpus all nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi
```

If that fails, the container toolkit is the problem, not LumaSense —
`docs/WORKSPACE_SETUP.md` §2.

If it succeeds but detection dies part-way through a recording, it is almost
certainly VRAM. `worker-gpu` runs at concurrency 1 for that reason; check
nothing has raised it, and check `shm_size` is still set.

### A Tamil report renders as empty boxes

The font is missing from the worker image. `fonts-noto-core` and
`fonts-noto-extra` are installed in `infra/worker.Dockerfile`; a modified image
that dropped them fails this way, and it fails silently — the PDF is produced
and is unreadable.

```bash
docker compose -f infra/docker-compose.yml exec worker-cpu fc-list :lang=ta
```

---

## Rotating a secret

**JWT secret.** Signs everyone out, which is the correct response to a suspected
compromise. Edit `infra/.env`, then:

```bash
docker compose -f infra/docker-compose.yml up -d api
```

**tus hook secret.** Must change in both services together:

```bash
docker compose -f infra/docker-compose.yml up -d api tusd
```

**Identity vault key.** Do not simply replace it. Put the new key first and keep
the old one after a comma, restart, and re-encrypt. Removing the old key before
re-encrypting orphans every stored name, permanently:

```
LUMASENSE_IDENTITY_VAULT_KEY=<new>,<old>
```

---

## Backup

Two things matter and they are not in the same place.

1. **The database** is hosted; use the provider's backups, and confirm the
   retention period matches what the ethics protocol requires.
2. **The vault key** is not in the database and cannot be recovered from it.
   Without it the backups decrypt to nothing but participant codes. It belongs
   offline, separately, and its absence should be treated as a data loss even
   when the database is intact.

Recordings in MinIO are covered by the study's retention policy rather than by
backup: a withdrawn participant's video is meant to be destroyed, and a backup
that restores it defeats the withdrawal.

---

## Before you escalate

Collect these; they are what any diagnosis starts from.

```bash
docker compose -f infra/docker-compose.yml ps
```

```bash
docker compose -f infra/docker-compose.yml logs --tail=300 --timestamps > /tmp/lumasense-logs.txt
```

Read the file before sending it. Logs are written to avoid clinical content and
signed URLs, but a stack trace can still contain a file path containing a
participant code, and that code is a pseudonymous identifier.
