# ---------------------------------------------------------------------------
# LumaSense AI task runner.
#
# Targets marked [laptop] are safe on the 8 GB dev laptop (Section 1.2).
# Targets marked [workspace] require the Ubuntu workspace PC with an NVIDIA GPU
# and MUST NOT be run on the dev laptop.
# ---------------------------------------------------------------------------
.DEFAULT_GOAL := help
SHELL := /bin/bash
export PYTHONPATH := $(CURDIR):$(CURDIR)/packages/shared/python:$(CURDIR)/pipeline:$(CURDIR)/ml:$(CURDIR)/services/api
COMPOSE := docker compose -f infra/docker-compose.yml

.PHONY: help
help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
	 | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'

# --- [laptop] shared clinical model -----------------------------------------
.PHONY: generate
generate: ## [laptop] Regenerate py/ts/dart mirrors from packages/shared/spec
	npx prettier --write "packages/shared/spec/**/*.json"
	python packages/shared/codegen/generate.py

.PHONY: generate-check
generate-check: ## [laptop] Fail if any generated mirror is stale
	python packages/shared/codegen/generate.py --check

# --- [laptop] quality gates -------------------------------------------------
.PHONY: lint
lint: generate-check lint-py lint-web ## [laptop] Run every linter

.PHONY: lint-py
lint-py: ## [laptop] ruff + black + mypy
	ruff check .
	black --check .
	mypy .

.PHONY: fmt
fmt: ## [laptop] Auto-format Python + TypeScript
	ruff check --fix .
	black .
	npm run format

.PHONY: lint-web
lint-web: ## [laptop] prettier + eslint + tsc
	npm run format:check
	npm run lint
	npm run typecheck

.PHONY: lint-mobile
lint-mobile: ## [workspace] dart format + flutter analyze
	cd apps/mobile && dart format --output=none --set-exit-if-changed lib test && flutter analyze --fatal-infos

.PHONY: test
test: ## [laptop] Laptop-safe tests only (mock mode, no DB/GPU/network)
	LUMASENSE_MODE=mock pytest -m "not gpu and not integration and not real_mode"

.PHONY: test-integration
test-integration: ## [workspace] Tests requiring postgres/redis/minio
	LUMASENSE_MODE=mock pytest -m integration

.PHONY: test-gpu
test-gpu: ## [workspace] Real-mode pipeline tests (GPU + model weights)
	LUMASENSE_MODE=real pytest -m "gpu or real_mode"

# --- [laptop] pipeline ------------------------------------------------------
.PHONY: detect-demo
detect-demo: ## [laptop] Run LumaSense Detect on a mock recording (no GPU, no file)
	bash scripts/process_video.sh --mock --activity a3 --participant MUL-0004

.PHONY: detect-demo-masked
detect-demo-masked: ## [laptop] Same, for a child who cannot point or reach
	bash scripts/process_video.sh --mock --activity a3 --participant MUL-0004 --no-point --no-reach

.PHONY: models
models-verify: ## [workspace] Re-verify model weight checksums
	bash scripts/download_models.sh --verify

# --- [laptop] ml ------------------------------------------------------------
.PHONY: ml-evaluate
ml-evaluate: ## [laptop] Agreement + calibration report for Profile and Predict
	python -m lumasense_ml.evaluate --cohort 250

.PHONY: ml-refit-demo
ml-refit-demo: ## [laptop] Refit the shipped demo model bundles
	python -m lumasense_ml.profile.train --demo
	python -m lumasense_ml.predict.train --demo

.PHONY: ml-tune
ml-tune: ## [laptop] Re-tune the confidence-calibration constant
	python ml/tune_calibration.py

# --- [laptop] database ------------------------------------------------------
# The database is hosted, so these run from the laptop: they are network clients,
# not a database server. Configuration and rationale: docs/DATABASE_DECISION.md
ALEMBIC := alembic -c services/api/alembic.ini

.PHONY: db-upgrade
db-upgrade: ## [laptop] Apply Alembic migrations to the configured database
	$(ALEMBIC) upgrade head

.PHONY: db-downgrade
db-downgrade: ## [laptop] Roll back the most recent migration
	$(ALEMBIC) downgrade -1

.PHONY: db-current
db-current: ## [laptop] Show the revision the database is on
	$(ALEMBIC) current --verbose

.PHONY: db-revision
db-revision: ## [laptop] Autogenerate a migration (make db-revision m="add x")
	$(ALEMBIC) revision --autogenerate -m "$(m)"

.PHONY: db-sql
db-sql: ## [laptop] Print the DDL without connecting, for review
	$(ALEMBIC) upgrade head --sql

.PHONY: db-seed
db-seed: ## [laptop] Load the synthetic demo dataset (12 participants)
	python services/api/scripts/seed_demo_data.py --reset

.PHONY: db-test
db-test: ## [laptop] API tests: models, migrations, crypto, seed (SQLite)
	python -m pytest services/api/tests -q

.PHONY: vault-key
vault-key: ## [laptop] Generate an identity-vault encryption key
	@python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

# --- [laptop] API contract --------------------------------------------------
.PHONY: api-schema
api-schema: ## [laptop] Export the OpenAPI schema and regenerate the web client types
	python services/api/scripts/export_openapi.py
	npm run generate:api --workspace @lumasense/web

# --- [laptop] web review ----------------------------------------------------
.PHONY: web-dev
web-dev: ## [laptop] Next.js dev server against MSW mock fixtures
	NEXT_PUBLIC_API_MODE=mock npm run dev --workspace @lumasense/web

.PHONY: web-test
web-test: ## [laptop] Web test suite (mock API, tokens, i18n parity)
	npm run test --workspace @lumasense/web

.PHONY: web-build
web-build: ## [laptop] Production build of the SLP web app
	NEXT_PUBLIC_API_MODE=mock npm run build --workspace @lumasense/web

# --- [workspace] stack ------------------------------------------------------
.PHONY: up
up: ## [workspace] Bring up the whole stack
	$(COMPOSE) up -d

.PHONY: down
down: ## [workspace] Stop the stack (keeps volumes)
	$(COMPOSE) down

.PHONY: migrate
migrate: ## [workspace] Apply Alembic migrations inside the container (self-hosted DB)
	$(COMPOSE) run --rm api alembic upgrade head

.PHONY: seed
seed: ## [workspace] Load demo data inside the container (self-hosted DB)
	$(COMPOSE) run --rm api python scripts/seed_demo_data.py

.PHONY: models
models: ## [workspace] Download + verify AI model weights
	bash scripts/download_models.sh

.PHONY: logs
logs: ## [workspace] Tail all service logs
	$(COMPOSE) logs -f
