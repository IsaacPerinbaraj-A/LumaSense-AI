# services/worker — Celery workers

**Phase:** P5

Queues: `qc`, `detect`, `profile`, `report`. The analysis chain is
`qc → detect → profile → report-refresh`, dispatched through the
`AnalysisProvider` interface so that `LUMASENSE_MODE=mock|real` changes **no
calling code**.

In `real` mode this service is the GPU consumer (`gpus: all` in
`infra/docker-compose.yml`). Never start it on the dev laptop.
