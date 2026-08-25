# services/worker — the analysis chain

Carries one recording from uploaded file to stored profile in four stages:

```
qc → detect → profile → report_refresh
```

The API enqueues them as a Celery chain and routes to **task names**
(`lumasense_worker.tasks.run_quality_control` and friends). It never imports
this package, which is what keeps torch out of the web process (build spec 1.2).

## Layout

| Path                             | What it is                                                                                                   |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| `lumasense_worker/steps/`        | What each stage does. Plain functions over a SQLAlchemy session. **No Celery import anywhere beneath here.** |
| `lumasense_worker/tasks.py`      | Thin Celery wrappers: job-row bookkeeping, retries.                                                          |
| `lumasense_worker/celery_app.py` | The application `celery -A` resolves.                                                                        |
| `lumasense_worker/report/`       | `snapshot.py` decides what a report contains; `render.py` turns it into a PDF.                               |
| `tests/`                         | Laptop-safe. In-memory SQLite, no broker, no bucket, no GPU.                                                 |

The split between `steps/` and `tasks.py` is the reason the clinical behaviour —
masking, short-circuiting a chain, refusing to profile thin evidence — is tested
on the development laptop, where Celery is not installed.

## Queues

Two, because the work is not alike:

| Queue           | Stages                      | Why                                                                              |
| --------------- | --------------------------- | -------------------------------------------------------------------------------- |
| `lumasense.gpu` | `qc`, `detect`              | Needs the GPU; minutes per recording; runs at concurrency 1–2.                   |
| `lumasense.cpu` | `profile`, `report_refresh` | CPU-only and cheap. Kept separate so report renders do not queue behind a video. |

## Running it

**Never on the development laptop.** In `real` mode this is the GPU consumer.

Configuration is read from `services/api/.env` first, then
`services/worker/.env` — the worker shares the API's database, storage and mode
settings by default, because a worker configured separately drifts from the API
it serves and the failure is silent.

```bash
celery -A lumasense_worker.celery_app worker -Q lumasense.gpu -c 1 --loglevel=info
```

```bash
celery -A lumasense_worker.celery_app worker -Q lumasense.cpu -c 2 --loglevel=info
```

## Behaviour worth knowing before changing anything

- **A quality-control failure is not an error.** It is a clinical result: the
  stage completes, the video is marked `qc_failed`, and the family is asked to
  record again with the verbatim spec message. It is never retried.
- **Each stage decides for itself whether to run.** A Celery chain of immutable
  signatures does not stop when a stage fails — every later task still receives
  its `video_id`. `steps/base.blocking_reason` is what stops a recording a
  family has been asked to replace from being profiled anyway.
- **Profiling waits for the whole session**, then refuses rather than thinning
  out. See the module docstring in `steps/profiling.py`.
- **Failure bookkeeping runs in its own transaction.** The transaction a failed
  stage was running in rolls back, and would take the row recording the failure
  with it.
- **A fetched recording is deleted in a `finally` block.** For the length of one
  analysis a child's video exists unencrypted on disk; that window is as narrow
  as the work allows.

## Known gaps

- `refresh_report` renders only reports that were requested and not yet
  produced. It does not re-issue a report a clinician already downloaded.
- Two report sections are assembled but not rendered, because the specification
  supplies no heading for them. See `docs/CLINICAL_DECISIONS.md` §2.18.
- Push notifications are sent with an empty device token: tokens are not yet
  persisted anywhere. The in-app `Notification` row is the durable record and is
  written correctly.
