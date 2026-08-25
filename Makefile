# ---------------------------------------------------------------------------
# LumaSense AI task runner.
#
# Targets marked [laptop] are safe on the 8 GB dev laptop (Section 1.2).
# Targets marked [workspace] require the Ubuntu workspace PC with an NVIDIA GPU
# and MUST NOT be run on the dev laptop.
# ---------------------------------------------------------------------------
.DEFAULT_GOAL := help
SHELL := /bin/bash
export PYTHONPATH := $(CURDIR):$(CURDIR)/packages/shared/python:$(CURDIR)/pipeline:$(CURDIR)/ml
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
migrate: ## [workspace] Apply Alembic migrations
	$(COMPOSE) run --rm api alembic upgrade head

.PHONY: seed
seed: ## [workspace] Load demo data for every screen and status
	$(COMPOSE) run --rm api python scripts/seed_demo_data.py

.PHONY: models
models: ## [workspace] Download + verify AI model weights
	bash scripts/download_models.sh

.PHONY: logs
logs: ## [workspace] Tail all service logs
	$(COMPOSE) logs -f
