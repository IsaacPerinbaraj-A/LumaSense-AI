# infra — deployment

**Phase:** P12

`docker-compose.yml` brings up the entire system with healthchecks: postgres,
redis, minio, tusd, api, worker, web, nginx, and optional mlflow. The worker
service is declared with the NVIDIA runtime (`gpus: all`) for `LUMASENSE_MODE=real`.

Also here: a Dockerfile per service, `nginx.conf`, and the complete `.env.example`
set documenting **every** variable. No secrets are ever committed.
