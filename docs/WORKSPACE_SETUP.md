# Workspace PC setup

Everything in this document runs on the **workspace PC**, never on the
development laptop. The build specification (Section 1.2) forbids running
Docker, the GPU pipeline or model downloads on the 8 GB development machine, and
the constraint is not advisory: the GPU worker alone wants more memory than that
laptop has.

---

## 1. What the machine needs

|         | Minimum                                         | Why                                                                                                              |
| ------- | ----------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| OS      | Ubuntu 22.04/24.04, **or Windows 11 + WSL2**    | Linux is the documented path. Windows runs it through Docker Desktop's WSL2 backend — see §2b.                   |
| RAM     | 32 GB (24 GB workable)                          | Detection holds several models plus decoded frames. 24 GB runs mock mode comfortably and real mode tightly.      |
| GPU     | NVIDIA, 8 GB VRAM, **Turing (RTX 20) or newer** | Detection runs at concurrency 1 on 8 GB. Verified on an RTX 5050 (Blackwell, sm_120) after the migration in §11. |
| Disk    | 250 GB free                                     | ~40 GB of images, ~10 GB of weights, and the video of every session until retention removes it.                  |
| Network | Outbound HTTPS                                  | The database is hosted (`docs/DATABASE_DECISION.md`).                                                            |

The system **starts** without a GPU — `worker-gpu` fails and everything else
comes up — which is how to check networking and TLS before the card arrives.
It cannot **analyse** anything without one in `real` mode.

---

## 2. Install the runtime

```bash
sudo apt-get update && sudo apt-get install -y ca-certificates curl git
```

```bash
curl -fsSL https://get.docker.com | sudo sh
```

```bash
sudo usermod -aG docker "$USER" && newgrp docker
```

Then the NVIDIA container toolkit, which is what lets a container see the card:

```bash
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
```

```bash
curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
```

```bash
sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit && sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker
```

**Verify before going further.** If this prints your card, the hard part is done:

```bash
docker run --rm --gpus all nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi
```

If it does not, stop here. Every later failure will be a symptom of this one,
and they will not look like it.

---

### 2b. Windows 11 instead of Ubuntu

Docker Desktop's WSL2 backend passes the GPU through, so the whole stack runs on
Windows. Three things differ, and all three fail quietly if missed.

**Install Docker Desktop and enable the WSL2 backend** (Settings → General →
"Use the WSL 2 based engine"). No NVIDIA container toolkit install is needed:
the Windows driver exposes the GPU into WSL2 by itself, unlike the Linux path.

**Give WSL enough memory.** WSL2 takes half the host's RAM by default. On a
24 GB machine that leaves 12 GB, and the worker is killed part-way through an
analysis with nothing in the logs explaining it. Create `.wslconfig` in your
Windows user folder:

```
[wsl2]
memory=18GB
processors=8
swap=8GB
```

Then `wsl --shutdown` and reopen Docker Desktop. Leaving about 6 GB for Windows
is right.

**Clone inside WSL, not on the Windows filesystem.** A repository under
`C:\Users\...` is reached through a 9p filesystem bridge, and Docker builds over
it are several times slower — which lands hardest on the one image that already
takes longest. Use the Linux side:

```bash
wsl
```

```bash
cd ~ && git clone https://github.com/IsaacPerinbaraj-A/LumaSense-AI.git && cd LumaSense-AI
```

Run every `docker compose` command from inside that WSL shell.

**Verify the GPU reaches a container** before going further:

```bash
docker run --rm --gpus all nvidia/cuda:12.8.0-base-ubuntu24.04 nvidia-smi
```

If this does not print your card, stop here. Every later failure is a symptom of
this one, and none of them will look like it.

---

## 3. Get the code

```bash
git clone https://github.com/IsaacPerinbaraj-A/LumaSense-AI.git && cd LumaSense-AI
```

---

---

## 3b. Running it without Docker

The whole system runs on one machine with no containers, no Redis and no MinIO.
For a study of this size that is the deployment, not a fallback.

**Install the packages once.** This is what makes `lumasense_api` importable
from any shell and any directory; without it every command needs `PYTHONPATH`
set by hand, and the failure is unhelpful — `Could not import module
"lumasense_api.main"`:

```bash
.venv\Scripts\pip.exe install -e backend
```

**Configuration** lives in `backend\.env`. Copy `backend\.env.example` and fill
in the database URLs, the identity-vault key and the JWT secret.

Two switches decide how much of the system is real. Both default to
`LUMASENSE_MODE`, so nothing changes unless set:

```
LUMASENSE_QUEUE_MODE=inline     # real analysis on a background thread, no broker
LUMASENSE_STORAGE_MODE=local    # video in a directory, no object store
```

**Backend:**

```bash
.venv\Scripts\uvicorn.exe lumasense_api.main:asgi_app --factory --reload --port 8000
```

**Frontend:**

```bash
npm run dev --workspace frontend
```

Set `NEXT_PUBLIC_API_MODE=real` in `frontend\.env.local` to talk to that backend
rather than to the MSW fixtures.

**Check the database is reachable** — `/health` answers without touching it,
`/health/ready` does not:

```bash
curl.exe http://localhost:8000/api/v1/health/ready
```

## 4. Configure

```bash
cp infra/.env.example infra/.env
```

Then edit `infra/.env`. Every value marked REQUIRED has no default — compose
refuses to start rather than falling back to something that looks like it works.

Generate the three secrets **on this machine** and paste them straight into the
file. Do not send them over email or chat, and do not reuse the development
values:

```bash
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(64))"
```

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

> **The vault key is not recoverable.** Losing
> `LUMASENSE_IDENTITY_VAULT_KEY` makes every participant name permanently
> unreadable. The hosted database holds only ciphertext, which is the design —
> but it means the key is the single point of failure for re-identification.
> Back it up offline, separately from the database, before anyone enrols a
> participant.

---

## 5. TLS

nginx terminates TLS and is the only container with a published port. Put
NIEPMD's certificate and key here:

```
infra/tls/fullchain.pem
infra/tls/privkey.pem
```

`infra/tls/` is gitignored. A private key must never reach the repository; if
one ever does, rotate it — deleting the commit does not undo the exposure.

**nginx will not start without both files.** For a first run before NIEPMD's
certificate exists, generate a self-signed pair so the stack can come up. A
browser will warn, which is correct — this is not a certificate anyone should
trust, and it must be replaced before a parent's phone ever connects:

```bash
mkdir -p infra/tls && openssl req -x509 -newkey rsa:2048 -nodes -days 365 -subj "/CN=lumasense.local" -keyout infra/tls/privkey.pem -out infra/tls/fullchain.pem
```

---

## 6. Model weights

Not baked into any image. They are large, individually licensed, and an image
carrying them could not be pushed to a registry NIEPMD does not control.

```bash
mkdir -p infra/models
```

Place the checkpoints there. The directory is mounted read-only at `/models`
and `infra/models/` is gitignored. Which checkpoints, and where each comes from,
is listed in `pipeline/README.md`.

Running with an empty `infra/models/` in `LUMASENSE_MODE=real` starts the worker
and fails the first detection task with a missing-model error. That is the
intended behaviour — the alternative would be silently producing fixtures and
labelling them real.

---

## 7. Migrate the database

Once, before the first start. Alembic needs the **session** pooler, which is why
`LUMASENSE_DATABASE_MIGRATION_URL` is a separate variable:

```bash
docker compose -f infra/docker-compose.yml run --rm api alembic -c backend/alembic.ini upgrade head
```

---

## 8. Start

Without the GPU worker — everything else, and all that mock mode needs:

```bash
docker compose -f infra/docker-compose.yml up -d --build
```

With it, once the GPU is known to work (§2 and §11):

```bash
docker compose -f infra/docker-compose.yml --profile gpu up -d --build
```

The GPU build downloads several gigabytes of wheels and takes a while. Watch it
settle:

```bash
docker compose -f infra/docker-compose.yml ps
```

Every service should reach `healthy`. `minio-init` is expected to show
`exited (0)` — it creates the bucket and stops.

---

## 9. Check it actually works

```bash
curl -fsS http://localhost/healthz
```

```bash
docker compose -f infra/docker-compose.yml exec api python -c "import urllib.request,json; print(json.load(urllib.request.urlopen('http://localhost:8000/api/v1/health/ready')))"
```

`/health/ready` touches the database. If it reports not-ready while `/health` is
fine, the problem is the connection string or the hosted database, not this
machine.

---

## 10. What is still open

Two things are not settled by any command in this document, and both are
NIEPMD's to decide before real participant data exists:

1. **Where participant video may be stored.** This deployment writes it to MinIO
   on this machine. Whether that satisfies the IEC protocol and the DPDP Act is
   an institutional question — see `docs/SECURITY_NOTES.md`.
2. **Whether clinical data may live on hosted PostgreSQL** — see
   `docs/DATABASE_DECISION.md`.

Bringing the stack up does not answer either.

---

## 11. GPU compatibility — read before buying or installing anything

The pinned vision stack is `torch==2.11.0+cu128` with `ultralytics==8.4.129`
(`backend/requirements-gpu.txt`).

**This section previously said the opposite, and was wrong after the migration
it describes.** It told a reader that an RTX 50-series card could not run real
mode. That was true of the old pin and has not been true since. If your copy
still says so, you are reading a stale checkout.

The old pin was `torch==2.5.1`, which ships CUDA 12.4 kernels reaching only
sm_90 — Hopper and Ada. A Blackwell card is sm_120, and every CUDA call failed
with `no kernel image is available for execution on the device`. No driver
fixes that: the kernels are not in the wheel.

`mmcv` is what made the upgrade a migration rather than a version bump — it
ships compiled operators built against one torch ABI, and `mmdet` depends on
it. Replacing detection and tracking with `ultralytics`, which ships no
compiled extensions, let torch move. `torch 2.11.0+cu128` builds for sm_75
through sm_120, which is **wider** than the old pin, not narrower.

So, concretely:

| Card                            | Mock mode | Real mode                            |
| ------------------------------- | --------- | ------------------------------------ |
| RTX 20/30/40/50-series, 8 GB+   | Yes       | Yes — sm_75 to sm_120                |
| A100 (sm_80), H100 (sm_90)      | Yes       | Yes                                  |
| GTX 10-series or older (Pascal) | Yes       | **No** — below sm_75, no kernels     |
| AMD, Intel Arc, Apple Silicon   | Yes       | **No** — no ROCm/XPU/MPS path exists |
| No GPU at all                   | Yes       | No                                   |

Run `python infra/probe/gpu_probe.py` on any new machine before anything else.
It reports the compute capability and checks that every library in the stack
loads and lines up. It does **not** check VRAM, and it does not process a
video — no video has been through this pipeline on any machine.

**Mock mode does not touch any of this.** It needs no GPU, installs no torch,
and exercises every path through the API, the worker, the web app and the
database. It is the right way to bring the system up, check networking, TLS and
the hosted database, and demonstrate it — on any of the three rows above.
