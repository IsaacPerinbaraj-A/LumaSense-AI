# infra — deployment

Runs on the **workspace PC**. Never on the development laptop (build spec 1.2).

Setup is `docs/WORKSPACE_SETUP.md`. When something is wrong, `docs/RUNBOOK.md`.

```bash
cd infra && cp .env.example .env && docker compose up -d --build
```

## What is here

| File                                                    | What it is                                                                      |
| ------------------------------------------------------- | ------------------------------------------------------------------------------- |
| `docker-compose.yml`                                    | The whole system. Every service has a healthcheck.                              |
| `api.Dockerfile`                                        | The API. CPU-only and small — it never decodes video or loads a model.          |
| `worker.Dockerfile`                                     | Two targets: `cpu` (profiling, reports) and `gpu` (quality control, detection). |
| `web.Dockerfile`                                        | The SLP workspace, built to a traced standalone server.                         |
| `tusd.Dockerfile` + `tusd/hooks/`                       | The resumable-upload sidecar and its post-finish adapter.                       |
| `nginx.Dockerfile` + `nginx.conf` + `proxy_common.conf` | The reverse proxy. TLS, rate limiting, security headers.                        |
| `.env.example`                                          | Every variable, documented. No secrets are ever committed.                      |

## Things worth knowing before changing any of it

**There is no `postgres` service.** The database is hosted PostgreSQL
(`docs/DATABASE_DECISION.md`). That is a decision, not an omission: NIEPMD has
no DBA, and an unmaintained self-hosted database holding clinical data on
children is a worse risk than a managed one.

**Only nginx publishes a port.** The API, MinIO, Redis and tusd talk over the
compose network and are unreachable from the LAN, so a misconfiguration in one
of them is not immediately an exposure.

**Two worker services, not one.** Quality control and detection need the GPU and
run at concurrency 1; profiling and report rendering are CPU-only and cheap. One
image for both would put a multi-gigabyte torch install into the container that
renders PDFs, and one queue for both would leave report renders sitting behind a
video.

**No CUDA base image.** The PyTorch CUDA wheels ship their own runtime; what the
container needs from the host is the driver, which the NVIDIA container runtime
provides. A CUDA base would add gigabytes to duplicate that.

**Model weights and TLS keys are mounted, never baked in.** `infra/models/` and
`infra/tls/` are gitignored.

**`NEXT_PUBLIC_*` is build-time.** Next.js inlines those values into the bundle.
Changing one means `docker compose build web`, not `restart web`.

## Not verified here

None of this has been run. The development laptop has no Docker, no GPU and no
NVIDIA runtime, so these files are written, reviewed and statically checked —
the compose file parses and `nginx -t` runs during the nginx image build — and
genuinely verified on the workspace PC. Expect the first `docker compose up` to
surface something only a running stack can.
