# Real mode, first run, workspace PC

No video has ever been through this pipeline. Not on this machine, not on any
machine. `LUMASENSE_MODE=real` has never produced a `QcResult` row anywhere in
this project's history, and the laptop-safe test suite is written specifically
to never touch that path (`Makefile:56` runs `-m "not gpu and not integration
and not real_mode"`).

So this is an experiment, not a deployment. Read section 1 before section 3.

---

## 1. What this gets you, and what it does not

**What it gets you.** One recording decoded by FFmpeg, sampled at 12 fps, run
through YOLO11x + ByteTrack for people and objects, MediaPipe for pose and face
location, SixDRepNet for head pose, L2CS-Net for gaze, then Whisper + Silero VAD

- pyannote for the audio half — and out the other end a quality-control report
  and a capability-masked behavioural feature set, stored in SQLite and visible in
  the web app. That is the whole of `run_qc` and `run_detection`
  (`backend/lumasense_pipeline/real/provider.py:59-104`).

**What it does not get you.**

- **Not a profile, from one recording.** `run_profile` refuses while any other
  recording in the same session is still in flight, and skips with
  `waiting_for_other_activities`
  (`backend/lumasense_worker/steps/profiling.py:87-109`). A profile needs all
  five activities of one session analysed. The report stage then skips too. On a
  single-activity run, expect `qc succeeded`, `detect succeeded`, `profile
cancelled`, `report_refresh cancelled` — and that is the correct outcome, not
  a failure.
- **Not a deployment.** No Docker, so no Postgres, no Redis, no MinIO, no tusd,
  no Celery, no nginx. SQLite in rollback-journal mode with a 5-second busy
  timeout, one process, one background thread. Everything in `infra/` is unused.
- **Not durable.** The inline queue's thread is a daemon
  (`backend/lumasense_worker/inline.py:105`). Kill the process — or let
  `--reload` restart it — and the run is lost with no log line and no redelivery.
- **Not a validated result.** Four of the six model checksums in
  `scripts/download_models.sh` are the literal string `PENDING` (lines 42, 43,
  46, 48), and two of the five download URLs are dead (section 2.4). Nothing
  produced by this run is traceable to a verified weight until those are pinned.
- **Not a PDF.** WeasyPrint needs a GTK runtime on Windows.
  `pdf_available()` catches bare `Exception`, so the report falls back to HTML
  with identical content (`backend/lumasense_worker/report/render.py:311-344`).
  The API still advertises it as a PDF
  (`backend/lumasense_api/api/routers/results.py:254` sets
  `pdf_available=bool(report.object_key)`). Do not install GTK for a first run.

---

## 2. Every blocker, fatal first

### 2.0 Two things must be decided before you start

**(a) `alembic upgrade head` cannot build this schema on SQLite.** Three
independent PostgreSQL-isms in `backend/alembic/versions/0001_initial_schema.py`,
all confirmed by generating the real offline DDL and running it against
`sqlite3`. Either apply the three edits in 2.1, or build the tables from the ORM
instead — section 4 gives the second route, which needs no code change and is
what the entire API test suite already does
(`backend/tests/api/conftest.py:72`).

**(b) Your working tree contains uncommitted fixes this run depends on. Do not
stash or discard them.** `git status` lists `backend/lumasense_worker/inline.py`,
`backend/lumasense_api/api/routers/media.py`, `backend/lumasense_api/jobs/*` and
`frontend/src/components/clinical/videos-panel.tsx` as modified. At HEAD, the
inline queue starts its worker thread inside `enqueue_analysis`, before the API
commits the job rows the thread is meant to claim — so every analysis leaves its
rows at `queued` forever and the recording is permanently locked behind the 409
guard. The working tree splits that into `enqueue_analysis` +
`dispatch(correlation_id)` (`backend/lumasense_worker/inline.py:73-133`) and
calls `dispatch` from a background task after `await session.commit()`
(`backend/lumasense_api/api/routers/media.py:854-858`). The same working tree
adds the "open session" control to the clinical videos panel
(`frontend/src/components/clinical/videos-panel.tsx:122`), which is the only way
any UI can open a recording session. `git checkout .` before this run would put
both defects back.

---

### FATAL — the migration emits schema-qualified DDL, and SQLite has no schemas

`backend/.env:45` ships `LUMASENSE_DB_SCHEMA=lumasense`, and the schema is bound
into the metadata once at import time
(`backend/lumasense_api/db/base.py:51-54`;
`backend/alembic/versions/0001_initial_schema.py:51`).

**Symptom.** The first statement of anything fails:
`sqlalchemy.exc.OperationalError: (sqlite3.OperationalError) unknown database
lumasense`. The seed script catches that and misreports it as "The schema is not
there yet. Apply the migrations first"
(`backend/scripts/seed_demo_data.py:1178-1186`), sending you to run migrations
that fail the same way.

**Fix.** Edit `backend\.env` so line 45 reads `LUMASENSE_DB_SCHEMA=` with nothing
after the equals. `Settings._blank_schema_is_none`
(`backend/lumasense_api/settings.py:228-233`) turns blank into `None`. **Do not
try to do this from PowerShell.** `$env:LUMASENSE_DB_SCHEMA = ""` _deletes_ the
variable rather than setting it to empty — verified on this machine, the name is
then absent from `os.environ` and the `.env` value wins.

### 2.1 FATAL — the migration also uses `~` and `now()`, which SQLite has never had

Two CHECK constraints use PostgreSQL's POSIX-regex operator
(`0001_initial_schema.py:67,68`) and forty columns default to `sa.text('now()')`
(grep count: 40; first at `:64-65`).

**Symptom, confirmed against `sqlite3` 3.45.1 on this machine.** With the schema
blanked, `alembic -c backend/alembic.ini upgrade head` gets past
`alembic_version` and dies on the first real table:
`sqlite3.OperationalError: near "~": syntax error`. Remove the regex checks and
the next failure is deferred and worse: `CREATE TABLE ... DEFAULT (now())` is
_accepted_ by SQLite, the migration appears to succeed, and then the first write
— seeding, creating a user, reserving an upload — fails with
`sqlite3.OperationalError: unknown function: now()`.

**Why nothing caught it.** The ORM gets both right. The regex constraints carry
`.ddl_if(dialect="postgresql")`
(`backend/lumasense_api/db/models/participant.py:105-112`) and the timestamps use
`sa.func.now()`, which compiles to `CURRENT_TIMESTAMP` on SQLite
(`backend/lumasense_api/db/base.py:150-158`). The migration file is a stale copy
that predates the guards, and every test builds its tables with
`Base.metadata.create_all` rather than running the migration.

**Fix, either one.**

- Code: in `0001_initial_schema.py`, delete the two `~` CheckConstraints (or
  guard them), and replace `sa.text('now()')` with `sa.func.now()` throughout.
- No code: build the tables from the ORM instead — section 4, step 17. Verified
  on this machine: 22 tables created against a real SQLite file.

### 2.2 FATAL — `LUMASENSE_MODE=real` in `backend/.env` does not reach the pipeline

This is the one that would have wasted the whole afternoon and produced a
plausible-looking result.

`backend/.env` is read by pydantic-settings, which populates `Settings` objects
and **does not write to `os.environ`**. The pipeline does not use `Settings`. It
reads the process environment directly:
`resolve_mode()` at `backend/lumasense_pipeline/config.py:63`,
`PipelineConfig.from_env()` at `:184` and `:190`, reached from
`get_provider()` (`backend/lumasense_pipeline/provider.py:91`) via
`analysis_provider()` (`backend/lumasense_worker/steps/provider.py:28`). There is
no `load_dotenv` call anywhere in `backend/`.

**Verified on this machine.** With `LUMASENSE_MODE` present only in
`backend/.env`, `Settings.mode` reads `mock`/`real` correctly while
`lumasense_pipeline.config.resolve_mode()` independently returns `mock`.

**Symptom.** With `real` set only in the file, the API resolves local storage
and the inline queue correctly, the analysis runs, the job rows go green, QC and
feature rows are written — and every one of them was produced by
`MockAnalysisProvider` from a deterministic seed. No GPU is ever touched. The
only visible tell is the `mode` column, which each stage stamps from
`provider.mode` (`steps/qc.py:82`, `steps/detect.py:101`).

**Fix.** Set `LUMASENSE_MODE=real` as a real environment variable in the
PowerShell session that starts uvicorn, _as well as_ in `backend\.env`. Setting
it in the shell also satisfies `Settings`, because `os.environ` outranks the
file. Section 6 does this. Then check the `mode` column, section 7.

### 2.3 FATAL — ffmpeg and ffprobe are not installed and are in no manifest

`backend/lumasense_pipeline/real/decoding.py:69` calls
`shutil.which(config.ffprobe_binary)`, and `config.py:155-156` names the bare
binaries. Neither is on PATH here (`where ffmpeg` and `where ffprobe` both find
nothing). They appear in no requirements file and no install step.

**Symptom.** The first real video fails before any GPU work:
`UndecodableVideoError: ffprobe is not on PATH; install FFmpeg on the workspace
PC`. In inline mode that reaches you only as a `failed` job row plus a traceback
in the uvicorn console. `extract_audio` (`decoding.py:260`) has no `which` guard
at all, so a missing _ffmpeg_ raises a bare
`FileNotFoundError: [WinError 2]` instead.

**No environment variable helps.** `PipelineConfig.from_env` reads `MODE`,
`MODEL_DIR`, `DEVICE`, `VISION_FPS`, `VISION_MAX_HEIGHT` and
`EXTRACTOR_VERSION` — never `ffmpeg_binary` or `ffprobe_binary`
(`config.py:176-191`). PATH is the only lever.

**Fix.** Install FFmpeg first, before the six gigabytes of wheels. Section 3,
step 2. It costs ninety seconds and it gates everything.

### 2.4 FATAL — two of the five weight URLs are dead

Checked against the GitHub API, no download performed:

| Manifest line                                                                   | Result                                          |
| ------------------------------------------------------------------------------- | ----------------------------------------------- |
| `scripts/download_models.sh:42` `Ahmednull/L2CS-Net` releases/download/**v1.0** | repository exists, **zero releases**            |
| `scripts/download_models.sh:43` `thohemp/6DRepNet` releases/download/**v1.0**   | repository exists, **zero releases, zero tags** |
| `:46` `ultralytics/assets` v8.4.0 `yolo11x.pt`                                  | present                                         |
| `:47` OpenAI `small.pt`                                                         | present, and its sha256 is the one pinned       |
| `:48` `snakers4/silero-vad` v5.1 `silero_vad.jit`                               | present, 2,269,612 bytes                        |

**Symptom.** `curl --fail` gets a 404 and `fetch()` calls
`die "download failed: <url>"` (`download_models.sh:107-108`) on the **first**
manifest entry. Nothing else downloads. The message names the URL and nothing
else — it looks like a network problem.

**Why it matters more than a broken link.** Both weights are hard requirements
at context-manager entry, before a single frame is processed:
`HeadPoseEstimator.__enter__` resolves `sixdrepnet/sixdrepnet_300wlp.pth`
(`backend/lumasense_pipeline/real/gaze.py:92`) and `GazeEstimator.__enter__`
resolves `l2cs/l2cs_gaze360_resnet50.pkl` (`gaze.py:146`). Without them the
DETECT stage cannot start.

**Fix.** Obtain both from the upstream projects' own distribution — each repo's
README links where its authors actually publish the checkpoint; neither is on
GitHub Releases. Place them at exactly these paths and let the script fill in the
rest (`fetch()` returns early for a file that already exists, `:96-99`):

```
models\l2cs\l2cs_gaze360_resnet50.pkl        (from L2CSNet_gaze360.pkl)
models\sixdrepnet\sixdrepnet_300wlp.pth      (from 6DRepNet_300W_LP_AFLW2000.pth)
```

Note `GazeEstimator` loads with `weights_only=True` (`gaze.py:152-154`), so the
`.pkl` must be a plain `state_dict`. A checkpoint that pickles objects raises
`UnpicklingError` there. That is deliberate — a checkpoint is data, and
`torch.load` unpickling a file from the internet is arbitrary code execution.

### 2.5 FATAL — Python 3.12 is required and only 3.11.9 is installed

`backend/pyproject.toml:28` declares `requires-python = ">=3.12"`. `py -0p`
lists `-V:3.11 *` and nothing else; the existing `.venv` is 3.11.9.

**Symptom.** `py -3.12 -m venv` prints `Python 3.12 not found!` and exits 103.
Reusing the 3.11 venv instead gives
`ERROR: Package 'lumasense-backend' requires a different Python: 3.11.9 not in
'>=3.12'`, nothing installs, and uvicorn then cannot import `lumasense_api`.

**3.12 is the right target — checked, not assumed.** All the pins that could
have blocked it publish cp312 win_amd64 wheels:
`mediapipe-0.10.18-cp312-cp312-win_amd64.whl`,
`torch-2.11.0+cu128-cp312-cp312-win_amd64.whl`,
`torchvision-0.26.0+cu128-cp312-cp312-win_amd64.whl`,
`torchaudio-2.11.0+cu128-cp312-cp312-win_amd64.whl`.

**Fix.** Install CPython 3.12 and build a _new_ venv, `.venv312`. Do not reuse
`.venv` — its packages are cp311 and the CUDA wheels are per minor version.

### 2.6 FATAL — nothing is importable, because there is no editable install

`importlib.util.find_spec('lumasense_api')` returns `None` in the current venv;
there is no `__editable__` hook in `site-packages`. `pytest` hides this because
the repo-root `conftest.py:22-31` prepends the paths for tests only.
`backend/lumasense_backend.egg-info/` is a stale leftover.

**Symptom.** `uvicorn lumasense_api.main:asgi_app --factory` from any shell VS
Code did not spawn: `ERROR: Error loading ASGI app. Could not import module
"lumasense_api.main"` — while `pytest` passes, so it reads as a broken install
rather than a missing step. `.vscode/settings.json` sets `PYTHONPATH` for the
integrated terminal only, which is why it sometimes works and sometimes does not.

**Fix.** `pip install -e backend`, after 3.12 exists. Section 3, step 10.

---

### HIGH — `LUMASENSE_MODEL_DIR` means two different things, and setting it breaks the profile stage

The obvious fix for "where do the weights live" is to set
`LUMASENSE_MODEL_DIR`. Do not. The same variable name is read by two unrelated
consumers:

- the pipeline, for the **GPU weight** directory
  (`backend/lumasense_pipeline/config.py:184`), from `os.environ`;
- `WorkerSettings.model_dir` (`backend/lumasense_worker/settings.py:116`), for
  the **LumaSense Profile bundle** directory, from `backend/.env` _and_ the
  process environment — handed straight to `load_profile_bundle`
  (`backend/lumasense_worker/steps/profiling.py:114-115`).

**Symptom.** Set it either way and the PROFILE stage raises
`ModelNotFoundError: no LumaSense Profile bundle at C:\...\models\profile.json.
Run: python -m lumasense_ml.profile.train --demo`. The call is outside the
`try` (`profiling.py:114`), so the stage fails rather than skipping, REPORT_REFRESH
stays `queued`, and the recording is then locked behind the 409 guard for ever.
Left unset, `model_path` returns `None`
(`worker/settings.py:229-235`) and the shipped demo bundle at
`backend/data/demo/profile.json` is used, which is correct.

**Fix.** Never set `LUMASENSE_MODEL_DIR`. Put the weights at `<repo>\models`,
which is `ModelPaths.model_dir`'s default `Path("models")`
(`config.py:33`, `:110`) resolved against the process CWD, and **always start
uvicorn from the repository root**. Ignore `docs/WORKSPACE_SETUP.md:237`, which
tells you to create `infra/models` — that path exists only for the Docker
bind-mount.

### HIGH — a failed stage locks the recording permanently

`_run_chain` marks the stage that raised and then `return`s
(`backend/lumasense_worker/inline.py:170-177`). The remaining stages' rows are
never touched and stay `queued`. `request_analysis` counts rows in
`("queued","running")` and refuses with 409 `analysis_already_running`
(`backend/lumasense_api/api/routers/media.py:807-818`). No route anywhere resets
or cancels a job row — `AnalysisJob` appears in `media.py` and nowhere else under
`api/routers/`.

**Symptom.** The first OOM, missing weight, or ffmpeg failure gives you
`detect failed`, `profile queued`, `report_refresh queued`, and every retry
returns 409 for ever. The Analyse button becomes a dead control on that video.

**Fix for this run.** Clear the stuck rows by hand — section 7 gives the
command. The code fix is to cancel the remaining `task_ids`, which `_run_chain`
already holds, before returning.

### HIGH — CORS is empty, so the browser cannot reach the API at all

`backend/.env:95` sets `LUMASENSE_CORS_ORIGINS=` and `main.py:106-114` installs
`CORSMiddleware` only when the list is non-empty. Without nginx the web app is
on `:3000` and the API on `:8000` — a genuine cross origin.

**Symptom.** Sign-in fails with
`Access to fetch at 'http://localhost:8000/api/v1/auth/login' from origin
'http://localhost:3000' has been blocked by CORS policy`. The UI shows only the
generic error. The upload PUT is worse: it carries `Authorization` and a
`video/webm` content type, so it preflights and fails after the parent has
already recorded.

**Fix.** `LUMASENSE_CORS_ORIGINS=http://localhost:3000` in `backend\.env`. The
comment two lines above it already says so; the value ships blank.
`docs/WORKSPACE_SETUP.md` §3b prescribes exactly this two-port layout and never
mentions it.

### HIGH — the database file and the media root both depend on the working directory

`local_storage_dir` defaults to the relative `"var/media"`
(`backend/lumasense_api/settings.py:117-124`), resolved against the process CWD;
a relative SQLite URL is `abspath`'d against `os.getcwd()` at connect time.
Evidence this has already bitten: `backend/var/media/videos/MUL-0001/` exists on
disk right now, written by a process whose CWD was `backend\`, while
`.vscode/tasks.json` sets `cwd: ${workspaceFolder}`.

**Symptom.** Start from a different directory and the app comes up with an empty
database and an empty media root — participants, videos and analyses all appear
to have vanished. Or QC fails with
`StorageError: could not fetch the requested object`
(`storage/local_backend.py:175-194`) because the key resolves under a different
`var\media`.

**Fix.** Set both absolutely in `backend\.env`, and start uvicorn from the
repository root anyway, because the model directory still depends on CWD (see
above).

### HIGH — `requirements-real.txt` is the wrong file for this machine, and probably will not resolve

Every line in it exists for a server that is not running here: `minio` (storage
is local), `celery` + `redis` (queue is inline), `firebase-admin` (push is
mocked — `push/__init__.py:150-153` falls back to `MockPushSender`), `weasyprint`
(optional). Worse, `mediapipe==0.10.18` needs `protobuf<5` — stated in
`backend/requirements-gpu.txt:56-58` — while `firebase-admin==7.4.0`
(`requirements-real.txt:26`) pulls `google-api-core`/`grpcio-status`, whose
current releases need `protobuf>=5`.

**Symptom.** `ResolutionImpossible` naming protobuf, after several minutes of
backtracking — the same failure the file's own comment describes for pyannote
4.x, arriving from the other direction.

**Fix.** Install `requirements.txt` + `requirements-gpu.txt` + `requirements-dev.txt`
only. Never `requirements-real.txt` on this machine.

### HIGH — `torchaudio` is required by two pins and named in no manifest

`requirements-gpu.txt:6-9` installs only torch and torchvision from the cu128
index. `silero-vad==5.1.2` (`:84`) and `pyannote.audio==3.3.2` (`:95`) both
depend on torchaudio, so pip resolves it from PyPI in the _second_ command —
a different index from the one torch came from.

**Symptom.** Best case a silent CUDA-variant mismatch. Worst case
`OSError: [WinError 127] The specified procedure could not be found` on
`import torchaudio`, which takes down the VAD stage and pyannote — the entire
audio half of the assessment — with an error that mentions no wheel index.

**Fix.** Put it in the first command alongside torch and torchvision. Section 3,
step 7.

### HIGH — `aiosqlite` is a dev-only pin, and this deployment's URL requires it

`requirements-dev.txt:15-18` pins it with the comment "Never used by a
deployment". It is in no file under `backend/requirements*.txt`. The
`sqlite+aiosqlite://` URL that this entire no-Docker shape depends on cannot
open without it.

**Symptom, on the fresh 3.12 venv.** `ModuleNotFoundError: No module named
'aiosqlite'` from `create_async_engine` at
`backend/lumasense_api/db/session.py:78`, on the first request that touches the
database.

**Fix.** Install `requirements-dev.txt` too. Section 3, step 8.

### HIGH — `setuptools` is pinned nowhere, and the whisper install depends on it

`requirements-gpu.txt:97-101` installs `openai-whisper` with
`--no-build-isolation` precisely so it builds against the venv's own setuptools
— and no file in the repository pins setuptools or wheel. On 3.12,
`python -m venv` installs neither; torch is the only reason one appears, with an
unbounded requirement.

**Symptom.** `ModuleNotFoundError: No module named 'pkg_resources'` — the exact
error `--no-build-isolation` exists to avoid — at the third command, after the
multi-gigabyte second command has already succeeded.

**Fix.** `pip install "setuptools==78.1.0" wheel` before the torch install.
`infra/probe/README.md:73-80` records 78.1.0 as the version actually validated.

---

### MEDIUM — the rest

- **`openai-whisper` is only a comment.** `grep -c '^openai-whisper'
backend/requirements-gpu.txt` returns 0; the name appears only inside the
  comment block at `:97-101`. Anyone rebuilding from the file alone gets a
  whisper-less venv, and the failure lands mid-analysis at
  `backend/lumasense_pipeline/real/audio.py:143`. Run all three commands.
- **Three OpenCV distributions overwrite one `cv2` directory.**
  `requirements-gpu.txt:49` pins `opencv-python-headless`, mediapipe declares
  `opencv-contrib-python`, ultralytics declares `opencv-python`. Upstream
  documents these as mutually exclusive. Symptom is a `DLL load failed while
importing cv2` or a missing attribute, months later. Check what actually
  landed — section 7.
- **`scripts/process_video.sh` cannot work on Windows.** Line 63 builds
  `PYTHONPATH` with a colon separator from an MSYS path, which Windows Python
  splits on `;` and treats as one nonexistent entry; line 65 invokes bare
  `python`, which in Git Bash resolves to the system 3.11, not the venv.
  `make detect-demo` is not an alternative: `make` is not installed, and
  `Makefile:10` has the same colon-joined `PYTHONPATH` plus three roots
  (`shared/python`, `pipeline`, `ml`) that no longer exist. Section 5 gives the
  PowerShell equivalent.
- **`--verify` can never succeed.** `verify()` dies on `PENDING` unless
  `PIN_CHECKSUMS=1` (`download_models.sh:73-79`), which `--verify` does not set,
  yet `:150` advertises `--verify` as the thing to run afterwards. Use
  `PIN_CHECKSUMS=1 bash scripts/download_models.sh` as the check command until
  the manifest is pinned.
- **`--print-checksums` output cannot be pasted back.** It prints two
  pipe-separated fields (`:66`) where the manifest needs three (`:26`), and its
  find filter has no `-name '*.bin'` (`:64`) so it cannot see the pyannote
  weight at all. Hand-merge the hashes into the existing lines, keeping each URL
  and replacing only the trailing `PENDING`.
- **`LUMASENSE_WORK_DIR` defaults to `/tmp/lumasense`**
  (`backend/lumasense_worker/settings.py:107-115`), which on Windows is
  `C:\tmp\lumasense`. Every child's recording is copied there unencrypted for the
  duration of each analysis (`backend/lumasense_worker/storage.py:43`). It is
  cleaned in a `finally`, but with `shutil.rmtree(..., ignore_errors=True)`
  (`storage.py:52`) — and Windows refuses to delete a file with an open handle,
  which `ignore_errors` swallows. Set it, and check the directory is empty
  afterwards.
- **`--reload` kills an analysis silently.** `docs/WORKSPACE_SETUP.md:154` and
  `.vscode/tasks.json` both use it, and format-on-save is enabled for Python in
  `.vscode/settings.json`. Touch any `.py` twenty minutes into a run and uvicorn
  restarts, the daemon thread dies with no log line, and the rows sit at
  `running` for ever. Drop `--reload`.
- **SQLite is in `journal_mode=delete` with a 5-second busy timeout.** Nothing
  in the repo issues a `PRAGMA`; both engines are built with no `connect_args`
  (`api/db/session.py:76-79`, `worker/db.py:82-83`). The exposure is narrow —
  `autoflush=False` on both sides means no write lock is held across the GPU
  section — so expect an occasional unexplained 500 on an upload while the
  worker commits, not a reproducible failure.
- **`with_for_update` is a silent no-op on SQLite.** The lock at
  `steps/profiling.py:78-83` that stops two workers writing two profiles for one
  session compiles away entirely on SQLite. Analyse one recording at a time.
- **Requirements headers still name pre-restructure paths.**
  `backend/requirements.txt:3` says `pip install -r services/api/requirements.txt`;
  `requirements-mock.txt:4` says `pipeline/requirements-mock.txt`;
  `requirements-dev.txt:5-7` lists four directories that no longer exist. Neither
  `services/` nor a top-level `pipeline/` is in this tree. Use the commands in
  section 3, not the ones in the file headers.
- **`infra/probe/README.md` puts Windows backslash paths inside ` ```bash `
  fences** (lines 19, 27, 31, 35, 66, 70, 79). Copy-pasted into the shell the
  fence names, bash eats the backslashes: `.venv-probeScriptspip.exe: command not
found`. Run those from PowerShell.
- **`backend/.env` currently holds a live Supabase connection string with a
  plaintext password.** Replacing the two URL lines as section 4 describes takes
  it out of the file. Rotate that database password — it has been sitting on
  disk.

---

## 3. Install

Every command is PowerShell unless the block says **Git Bash**. Every path is
absolute. Nothing here prints a secret.

**Step 1 — install CPython 3.12.** Tick "py launcher" if the installer offers it.

```powershell
winget install --id Python.Python.3.12 --source winget
```

**Step 2 — install FFmpeg.** Before the wheels, not after: it gates everything
and costs ninety seconds.

```powershell
winget install --id Gyan.FFmpeg --source winget
```

**Step 3 — open a NEW PowerShell window** so both land on PATH, then confirm.
Expect a `-V:3.12` line and an ffprobe version banner.

```powershell
py -0p; ffprobe -version
```

**Step 4 — confirm the uncommitted fixes are still there.** This must list
`backend/lumasense_worker/inline.py` and
`frontend/src/components/clinical/videos-panel.tsx`. If it does not, see 2.0(b).

```powershell
git -C C:\Users\isaac\GitHub\LumaSense-AI status --porcelain
```

**Step 5 — create the 3.12 venv.** A new one. `.venv` stays as it is.

```powershell
py -3.12 -m venv C:\Users\isaac\GitHub\LumaSense-AI\.venv312
```

**Step 6 — pin the build tools.** `--no-build-isolation` in step 9 depends on
these existing in the venv, and nothing in the repository pins them.

```powershell
& C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\python.exe -m pip install -U pip "setuptools==78.1.0" wheel
```

**Step 7 — torch, torchvision and torchaudio, all three from the cu128 index.**
CUDA 12.8 is the first release that knows Blackwell exists; torchaudio is here
rather than in step 8 so it cannot be resolved from PyPI against a different
CUDA build.

```powershell
& C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\pip.exe install --index-url https://download.pytorch.org/whl/cu128 torch==2.11.0+cu128 torchvision==0.26.0+cu128 torchaudio==2.11.0+cu128
```

**Step 8 — the GPU stack and the API's own dependencies.** `requirements-dev.txt`
is included for `aiosqlite`, which this deployment shape cannot run without.
`requirements-real.txt` is deliberately absent.

```powershell
& C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\pip.exe install -r C:\Users\isaac\GitHub\LumaSense-AI\backend\requirements.txt -r C:\Users\isaac\GitHub\LumaSense-AI\backend\requirements-gpu.txt -r C:\Users\isaac\GitHub\LumaSense-AI\requirements-dev.txt
```

**Step 9 — whisper, which ships as source only.**

```powershell
& C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\pip.exe install --no-build-isolation openai-whisper==20240930
```

**Step 10 — the editable install.** This is what makes `lumasense_api`
importable from any shell and any directory.

```powershell
& C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\pip.exe install -e C:\Users\isaac\GitHub\LumaSense-AI\backend
```

---

## 4. Weights, configuration, database

**Step 11 — create the weight directories.**

```powershell
New-Item -ItemType Directory -Force C:\Users\isaac\GitHub\LumaSense-AI\models\l2cs, C:\Users\isaac\GitHub\LumaSense-AI\models\sixdrepnet, C:\Users\isaac\GitHub\LumaSense-AI\models\yolo, C:\Users\isaac\GitHub\LumaSense-AI\models\whisper, C:\Users\isaac\GitHub\LumaSense-AI\models\silero, C:\Users\isaac\GitHub\LumaSense-AI\models\pyannote
```

**Step 12 — place the two weights whose URLs are dead** (blocker 2.4), by hand,
from the upstream projects' own distribution, at exactly:

```
C:\Users\isaac\GitHub\LumaSense-AI\models\l2cs\l2cs_gaze360_resnet50.pkl
C:\Users\isaac\GitHub\LumaSense-AI\models\sixdrepnet\sixdrepnet_300wlp.pth
```

**Step 13 — put the Hugging Face token in a gitignored file, using an editor,
not the terminal.** Create `C:\Users\isaac\GitHub\LumaSense-AI\backend\.env.worker`
containing one line, `HUGGINGFACE_TOKEN=hf_...`. That file is gitignored by
`.gitignore:7` (`.env.*`), and `WorkerSettings` reads it with
`extra="ignore"` so the line is inert as configuration
(`backend/lumasense_worker/settings.py:37-73`). The token must belong to the
account that accepted the licence at `hf.co/pyannote/segmentation-3.0`. If you
skip this, the script warns and continues: vocal turn-taking is unavailable and
every other audio feature still works (`download_models.sh:128-135`).

**Step 14 — download the remaining weights. GIT BASH, not PowerShell.** The
script needs `bash`, `curl` and `sha256sum`, all present in Git Bash here. The
token is exported from the file, so it never appears on a command line or in
shell history. `PIN_CHECKSUMS=1` is required because four checksums are
`PENDING`; without it the script refuses to proceed, by design.

```bash
cd /c/Users/isaac/GitHub/LumaSense-AI && export HUGGINGFACE_TOKEN="$(grep -m1 '^HUGGINGFACE_TOKEN=' backend/.env.worker | cut -d= -f2-)" && PIN_CHECKSUMS=1 bash scripts/download_models.sh
```

**Step 15 — edit `backend\.env` in the editor.** Change these five lines and add
two. Do not do any of it from PowerShell — `$env:X = ""` deletes a variable
rather than blanking it.

```
LUMASENSE_MODE=real
LUMASENSE_DATABASE_URL=sqlite+aiosqlite:///C:/Users/isaac/GitHub/LumaSense-AI/lumasense.db
LUMASENSE_DATABASE_MIGRATION_URL=sqlite+aiosqlite:///C:/Users/isaac/GitHub/LumaSense-AI/lumasense.db
LUMASENSE_DB_SCHEMA=
LUMASENSE_CORS_ORIGINS=http://localhost:3000
LUMASENSE_QUEUE_MODE=inline
LUMASENSE_STORAGE_MODE=local
LUMASENSE_LOCAL_STORAGE_DIR=C:/Users/isaac/LumaSense/media
LUMASENSE_WORK_DIR=C:/Users/isaac/LumaSense/work
```

Forward slashes, not backslashes — a backslash in a `.env` value is mangled.
Leave `LUMASENSE_JWT_SECRET` and `LUMASENSE_IDENTITY_VAULT_KEY` exactly as they
are; both are already set and neither should ever be echoed. Do **not** add
`LUMASENSE_MODEL_DIR` — see the first HIGH blocker.

**Step 16 — the frontend's own file.** Also gitignored by `.gitignore:7`.

```powershell
Set-Content -Encoding utf8 C:\Users\isaac\GitHub\LumaSense-AI\frontend\.env.local "NEXT_PUBLIC_API_MODE=real`nNEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1`nNEXT_PUBLIC_DEFAULT_LOCALE=en"
```

**Step 17 — build the schema.** `alembic upgrade head` cannot do this on SQLite
(blocker 2.1). This creates the same 22 tables from the ORM, which is what the
API test suite does. Run it from the repository root.

```powershell
cd C:\Users\isaac\GitHub\LumaSense-AI; @'
import asyncio
import lumasense_api.db.models  # registers every table
from lumasense_api.db.base import Base
from lumasense_api.settings import get_settings
from sqlalchemy.ext.asyncio import create_async_engine

settings = get_settings()
assert settings.db_schema is None, f"blank LUMASENSE_DB_SCHEMA first, got {settings.db_schema!r}"
assert settings.is_sqlite, f"expected a sqlite URL, got {settings.database_url.split('://')[0]}"

async def main():
    engine = create_async_engine(settings.database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    await engine.dispose()
    print("tables:", len(Base.metadata.tables))

asyncio.run(main())
'@ | & C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\python.exe -
```

**Step 18 — seed the demo dataset.** Twelve synthetic participants, seven
accounts. The password is a committed constant at
`backend/scripts/seed_demo_data.py:114`; read it there, do not echo it.

```powershell
cd C:\Users\isaac\GitHub\LumaSense-AI; & C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\python.exe C:\Users\isaac\GitHub\LumaSense-AI\backend\scripts\seed_demo_data.py --reset
```

---

## 5. The pipeline on its own, before the API

This is the step that tells you whether the GPU stack works, with no database,
no storage, no queue and no browser in the way. If it fails here you have one
suspect instead of six. `scripts/process_video.sh` is the intended tool and
cannot run on Windows (see MEDIUM); this is its embedded Python, driven directly.

Use a real recording — a 30-second clip of a person is enough. `a3` is the
joint-attention activity.

**Step 19 — one video through `analyse()`.**

```powershell
cd C:\Users\isaac\GitHub\LumaSense-AI; $env:LUMASENSE_MODE = 'real'; @'
import sys
from pathlib import Path
from lumasense_pipeline import AnalysisRequest, PipelineConfig, VideoRef, get_provider
from lumasense_pipeline.orchestrator import analyse
from lumasense_shared import Activity
from lumasense_shared.masking import CapabilityProfile

path = Path(sys.argv[1])
config = PipelineConfig.from_env()
print("mode:", config.mode, " device:", config.device, " model_dir:", config.models.model_dir.resolve())

provider = get_provider(config)
outcome = analyse(
    AnalysisRequest(
        video=VideoRef(video_id=path.stem, participant_code="MUL-0001",
                       activity=Activity(sys.argv[2]), path=path),
        capabilities=CapabilityProfile(),
    ),
    provider,
)
print("provider:", provider.mode.value)
print("qc pass:", outcome.qc.overall_pass,
      " failed:", [d.value for d in outcome.failed_dimensions])
if outcome.features:
    masked = set(outcome.features.masked_keys)
    print("features:", len([k for k in outcome.features.values if k not in masked]),
          "scoreable,", len(masked), "masked")
'@ | & C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\python.exe - "C:\Users\isaac\Videos\clip.mp4" a3
```

`mode:` must print `AnalysisMode.REAL` and `provider:` must print `real`. If
either says `mock`, blocker 2.2 has you and the numbers below it are fixtures.

---

## 6. The API and the web app

**Step 20 — start the API.** From the repository root, because the model
directory resolves against the CWD. No `--reload`. The two `$env:` lines are the
fix for blocker 2.2 — the file alone does not reach the pipeline.

```powershell
cd C:\Users\isaac\GitHub\LumaSense-AI; $env:LUMASENSE_MODE = 'real'; $env:LUMASENSE_DEVICE = 'cuda'; & C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\uvicorn.exe lumasense_api.main:asgi_app --factory --port 8000
```

**Step 21 — in a second PowerShell window, start the web app.**

```powershell
cd C:\Users\isaac\GitHub\LumaSense-AI; npm run dev --workspace frontend
```

**Step 22 — the loop, in the browser at `http://localhost:3000`.** Sign in as
`slp1@niepmd.example` with the seeded password, open a participant, and use
**Open session** in the videos panel
(`frontend/src/components/clinical/videos-panel.tsx:122-165`) to create a fresh
`baseline` session. Then sign in as `parent1@example.com` — the guardian of
MUL-0001, 0003, 0005, 0006, 0007, 0008, 0010 and 0012 — and record an activity
at `/record/<code>`. Finally sign back in as the SLP and press **Analyse** on the
new recording (`videos-panel.tsx:339-345`).

A parent cannot trigger analysis: `request_analysis` is `ClinicianDep`
(`backend/lumasense_api/api/routers/media.py:773`), a parent is deliberately
outside `CLINICAL_ROLES` (`api/deps.py:33,45`), and nothing in `lumasense_api`
ever constructs a `Notification` row — the only `UPLOAD_RECEIVED` in the codebase
is in the seed script. So an uploaded recording sits at `qc_pending` with nobody
told. A clinician must press the button.

**Without a webcam,** an SLP can do the whole loop over HTTP, because
`RECORDING_ROLES` includes `Role.SLP` (`api/deps.py:49`). Capture the token into
a variable and never display it:

```powershell
$pw = & C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\python.exe -c "import re,pathlib; print(re.search(r'^DEMO_PASSWORD = \"(.+)\"', pathlib.Path(r'C:\Users\isaac\GitHub\LumaSense-AI\backend\scripts\seed_demo_data.py').read_text(encoding='utf-8'), re.M).group(1))"; $tok = (Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/auth/login -ContentType application/json -Body (@{email='slp1@niepmd.example'; password=$pw} | ConvertTo-Json)).access_token; $pw = $null; "token captured: $($tok.Length -gt 0)"
```

```powershell
$h = @{ Authorization = "Bearer $tok" }; $ticket = Invoke-RestMethod -Method Post -Headers $h -Uri "http://localhost:8000/api/v1/sessions/<SESSION-ID>/uploads?activity=a3&transport=direct"; Invoke-RestMethod -Method Put -Headers $h -ContentType 'video/mp4' -InFile C:\Users\isaac\Videos\clip.mp4 -Uri "http://localhost:8000/api/v1$($ticket.upload_endpoint)?duration_s=30&width=1920&height=1080"; Invoke-RestMethod -Method Post -Headers $h -Uri "http://localhost:8000/api/v1/videos/$($ticket.video_id)/analyse"
```

Only `video/mp4` and `video/webm` are accepted
(`media.py:87-91`); anything else is 415 before the database is touched.

---

## 7. What to check, after each stage

**After step 8 — the wheels landed as pinned.** All three torch lines must still
show `+cu128`; a later resolution can silently replace them.

```powershell
& C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\pip.exe list | findstr /I "torch opencv mediapipe ultralytics numpy"
```

If more than one `opencv-*` appears, they have overwritten one another's `cv2`
directory. `pip uninstall opencv-python opencv-contrib-python`, then
`pip install --no-deps opencv-python-headless==4.10.0.84`.

**After step 10 — everything imports, and the GPU is real.** One line that would
have caught the torchaudio gap, the whisper comment and the OpenCV collision.

```powershell
& C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\python.exe -c "import torch,torchaudio,torchvision,cv2,mediapipe,ultralytics,whisper,numpy,soundfile,sixdrepnet; import lumasense_api,lumasense_worker,lumasense_pipeline; print('imports ok'); print('cuda',torch.cuda.is_available(),torch.version.cuda,torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')"
```

Then check that `sixdrepnet` has not dragged torch backwards, and that its
constructor still takes the two keywords `gaze.py:92-96` passes:

```powershell
& C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\python.exe -c "import inspect,sixdrepnet,torch; print(torch.__version__); print(inspect.signature(sixdrepnet.SixDRepNet.__init__))"
```

**After step 14 — six files, all non-trivial in size.** A zero-byte or
few-kilobyte file is a saved HTML error page.

```powershell
Get-ChildItem -Recurse C:\Users\isaac\GitHub\LumaSense-AI\models -File | Select-Object FullName, Length
```

Expect `l2cs_gaze360_resnet50.pkl`, `sixdrepnet_300wlp.pth`, `yolo11x.pt`,
`whisper\small.pt`, `silero_vad.jit` (2,269,612 bytes exactly), and
`pyannote\segmentation-3.0.bin` if the token worked.

**After step 17 — the tables are there and the file is where you meant.**

```powershell
& C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect(r'C:\Users\isaac\GitHub\LumaSense-AI\lumasense.db'); print('tables:', c.execute(\"select count(*) from sqlite_master where type='table'\").fetchone()[0])"
```

**After step 18 — twelve participants and seven users.**

```powershell
& C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect(r'C:\Users\isaac\GitHub\LumaSense-AI\lumasense.db'); print('participants', c.execute('select count(*) from participants').fetchone()[0], 'users', c.execute('select count(*) from users').fetchone()[0])"
```

**After step 20 — the API is up and the database is reachable.** `/health`
answers without touching the database; `/health/ready` does not.

```powershell
Invoke-RestMethod http://localhost:8000/api/v1/health/ready
```

**After step 22 — the single most important check of the whole run.** Every
stage stamps the provider it used (`steps/qc.py:82`, `steps/detect.py:101`). If
this prints `mock`, the GPU never ran and blocker 2.2 has you.

```powershell
& C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect(r'C:\Users\isaac\GitHub\LumaSense-AI\lumasense.db'); print('qc:', c.execute('select mode, passed from qc_results order by rowid desc limit 3').fetchall()); print('features:', c.execute('select mode from feature_vectors order by rowid desc limit 3').fetchall())"
```

**Watch the chain while it runs.** Four rows, in order.

```powershell
& C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect(r'C:\Users\isaac\GitHub\LumaSense-AI\lumasense.db'); [print(r) for r in c.execute('select stage, status, attempts, detail from analysis_jobs order by queued_at desc limit 8')]"
```

**When a stage fails, clear the rows before retrying.** Otherwise every
subsequent `POST /videos/{id}/analyse` returns 409 `analysis_already_running` for
ever — there is no route that resets a job row. Stop uvicorn first.

```powershell
& C:\Users\isaac\GitHub\LumaSense-AI\.venv312\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect(r'C:\Users\isaac\GitHub\LumaSense-AI\lumasense.db'); n=c.execute(\"delete from analysis_jobs where status in ('queued','running','failed')\").rowcount; c.execute(\"update videos set status='uploaded' where status='processing'\"); c.commit(); print('cleared', n)"
```

**After every run — the scratch directory is empty.** `rmtree` is called with
`ignore_errors=True` and Windows will not delete a file with an open handle, so
a surviving file here is an unencrypted recording of a child that nothing is
scheduled to remove.

```powershell
Get-ChildItem -Recurse C:\Users\isaac\LumaSense\work, C:\tmp\lumasense -ErrorAction SilentlyContinue
```

`C:\tmp\lumasense` is in that list on purpose: it is where the default would have
put them if step 15 was missed.

---

## 8. The VRAM question

**What is actually held at once.** `_analyse` opens five context managers
together (`backend/lumasense_pipeline/real/provider.py:130-135`): `PoseEstimator`,
`HeadPoseEstimator`, `GazeEstimator`, `ObjectDetector` and `ByteTrackTracker`.
Three of those put weights on the GPU — YOLO11x (`objects.py:139`, and every
`predict` call passes `device=`), SixDRepNet (`gaze.py:92-96`), and the vendored
L2CS ResNet50 (`gaze.py:146-155`). `PoseEstimator` and the face detector inside
`GazeEstimator` are legacy `mp.solutions` MediaPipe graphs, which run on CPU;
`ByteTrackTracker` holds no model.

**The audio models are not concurrent with them.** The vision `with` block closes
at `provider.py:165` and `AudioAnalyzer` — Whisper small, Silero VAD, pyannote
segmentation — is opened afterwards at `:177`. So the peak is the three vision
models plus YOLO's activations at 720p, not all eight.

**There is no `torch.cuda.empty_cache()` anywhere in the repository** —
confirmed by grep across `backend/`. Each `__exit__` sets `self._model = None`,
which returns the blocks to PyTorch's caching allocator but not to the driver.
Within one process that is harmless: the next allocation reuses the pool. Across
processes it is not — `nvidia-smi` will show the high-water mark reserved for as
long as uvicorn lives, and the provider is cached for the life of the process
(`backend/lumasense_worker/steps/provider.py:21-28`), so it never shrinks.

**If it runs out.** The error is
`torch.OutOfMemoryError: CUDA out of memory` in the uvicorn console, surfacing as
a `failed` DETECT row — and it leaves PROFILE and REPORT_REFRESH at `queued`, so
clear them (section 7) before each retry. Try these in order; the first four
need no code change.

1. **Close the other GPU consumers first.** Chrome with hardware acceleration
   and VS Code's renderer can hold well over a gigabyte between them, and this
   run has a browser open by design. Check with `nvidia-smi` before starting.
2. **Halve the frame size.** `LUMASENSE_VISION_MAX_HEIGHT` is read by
   `PipelineConfig.from_env` (`config.py:180`); the floor is 240
   (`config.py:96-97`). This is where YOLO's activation memory comes from.

   ```powershell
   $env:LUMASENSE_VISION_MAX_HEIGHT = '480'
   ```

3. **Reduce fragmentation.** Relevant precisely because nothing calls
   `empty_cache`: the allocator cannot return a fragmented pool.

   ```powershell
   $env:PYTORCH_CUDA_ALLOC_CONF = 'expandable_segments:True'
   ```

4. **Sample less densely.** `LUMASENSE_VISION_FPS` (`config.py:177`) has a hard
   floor of 6, below which `SamplingConfig.__post_init__` refuses on the grounds
   that the protocol cannot resolve a gaze shift (`config.py:91-95`). This
   shortens the run more than it lowers the peak, but it is free.

   ```powershell
   $env:LUMASENSE_VISION_FPS = '6'
   ```

5. **Use a smaller detector.** `yolo11x` is the largest YOLO11 variant, ~57M
   parameters; `yolo11l` is ~25M and `yolo11m` ~20M. This means editing
   `ModelPaths.object_detector` (`backend/lumasense_pipeline/config.py:115`) and
   the manifest entry (`scripts/download_models.sh:46`), and it is a deviation
   from the pinned protocol that has to be recorded for NIEPMD — the file's own
   comments are explicit that every version that moves must be justified.
6. **Prove correctness on the CPU.** Slow — likely an hour or more for a
   three-minute recording — but it separates "the pipeline is wrong" from "the
   card is too small". `HeadPoseEstimator` already handles it, passing
   `gpu_id=-1` when the device is not CUDA (`gaze.py:94`).

   ```powershell
   $env:LUMASENSE_DEVICE = 'cpu'
   ```

**What no amount of tuning fixes.** `RealAnalysisProvider._cache` keeps every
analysed video's timeline and measurements for the life of the process, with no
eviction (`provider.py:43`, written back at `:202`). That is system RAM, not
VRAM, and it is deliberate — the `qc -> detect` chain must not decode twice — but
across a long uvicorn session it only grows. Restart the API between batches.

---

## 9. Unknowns — things this document cannot answer without the run

- Whether the nine pinned packages plus roughly sixty unpinned transitive
  dependencies resolve as one pip transaction against today's indexes. The
  candidate venv proved it once on an earlier date; index state has moved.
- Whether `pyannote.audio` 3.3.2's checkpoint loads under torch 2.11, which
  flipped `torch.load`'s `weights_only` default. `audio.py:141` calls
  `Model.from_pretrained` on the raw `.bin`; the `AudioMetaData` shim at
  `:81-117` covers the import, not the load. A plausible
  `UnpicklingError: Weights only load failed` lives here.
- Whether the two `Permissions-Policy` headers compose as intended.
  `frontend/next.config.mjs:48` sets `camera=()` for `/:path*` and `:64` sets
  `camera=(self)` for `/record/:path*`, and both match the recorder's URL. Read
  as a structured dictionary the later declaration should win, and the comment
  at `:52-57` records that this exact header once shipped forbidding the app's
  own camera. Only a real browser load settles it: if `getUserMedia` rejects
  before any permission prompt appears, that is the cause.
- Whether 8 GB holds the three vision models plus 720p activations.
  `docs/WORKSPACE_SETUP.md:16` calls 24 GB of system RAM "tight", and
  `infra/probe/README.md` is explicit that the probe does not check VRAM.
- Whether the DETECT stage leaves a file handle open on the scratch recording,
  which decides whether the Windows `rmtree` failure is theoretical or a real
  silent leak of unencrypted child video.
- Whether `extract_audio` (`decoding.py:260`) deadlocks on a long recording. It
  uses `subprocess.run` with `capture_output` and **no timeout**, where the
  `ffprobe` call sets a 60-second ceiling, and buffers the whole decoded
  waveform in memory. A five-minute 16 kHz mono track is about 10 MB, so it is
  probably fine, and nothing has ever exercised it.
- Whether `C:\tmp` is creatable by this account, which is what a missed step 15
  would depend on. A denial appears as a `PermissionError` from inside the
  storage step, not at startup.
