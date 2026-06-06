# DataBuddy-BI v0.1 — Makefile
# Sprint 1 Task 1.6 follow-up
#
# Common dev workflows, one word each.
# All targets are idempotent — safe to re-run.

# --- paths ---
PY     := .venv/Scripts/python.exe
PIP    := .venv/Scripts/pip.exe
PYTEST := .venv/Scripts/pytest.exe
RUFF   := .venv/Scripts/ruff.exe
BLACK  := .venv/Scripts/black.exe
DOCKER := docker compose
PG_DSN := postgresql://postgres:postgres@localhost:5432/databuddy
PG_CONTAINER := databuddy-pg

# --- env (exported to subshells) ---
export DATABASE_URL := $(PG_DSN)
export DORIS_HOST   := localhost
export DORIS_PORT   := 9030
export DORIS_USER   := root
export DORIS_PASSWORD:=
export DORIS_DATABASE := databuddy_demo

.DEFAULT_GOAL := help

.PHONY: help
help: ## Show this help
	@echo "DataBuddy-BI v0.1 — common dev commands"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

# --- install / setup ---

.PHONY: install
install: ## Install backend deps in .venv
	$(PIP) install -e ./backend[dev]

.PHONY: venv
venv: ## Create .venv (one-time)
	python -m venv .venv

.PHONY: up-db
up-db: ## Start Postgres 16 in Docker (idempotent)
	@if docker ps -a --format '{{.Names}}' | grep -q '^$(PG_CONTAINER)$$'; then \
		echo "$(PG_CONTAINER) exists, starting if needed"; \
		docker start $(PG_CONTAINER) 2>/dev/null || true; \
	else \
		docker run -d --name $(PG_CONTAINER) -p 5432:5432 \
			-e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=databuddy \
			postgres:16-alpine; \
	fi
	@echo "waiting for PG to be ready..."
	@docker exec $(PG_CONTAINER) pg_isready -U postgres || sleep 2

.PHONY: migrate
migrate: up-db ## Apply DB migrations
	$(PY) -m scripts.apply_migration backend/app/db/migrations/001_init.sql

# --- tests ---

.PHONY: test
test: ## Run all backend tests
	cd backend && $(PYTEST) tests/ -v

.PHONY: test-fast
test-fast: ## Run tests, fail fast on first error
	cd backend && $(PYTEST) tests/ -x --tb=short

.PHONY: test-unit
test-unit: ## Run only unit tests
	cd backend && $(PYTEST) tests/unit/ -v

.PHONY: test-integration
test-integration: up-db ## Run integration tests (needs PG)
	cd backend && $(PYTEST) tests/integration/ -v

.PHONY: coverage
coverage: ## Run tests with coverage report
	cd backend && $(PYTEST) tests/ --cov=app --cov-report=term-missing

# --- code quality ---

.PHONY: lint
lint: ## Run ruff + black check
	cd backend && $(RUFF) check app/ tests/ && $(BLACK) --check app/ tests/

.PHONY: format
format: ## Run ruff fix + black format
	cd backend && $(RUFF) check --fix app/ tests/ && $(BLACK) app/ tests/

# --- data ---

.PHONY: gen-data
gen-data: ## Generate mock data (1% scale for fast iteration)
	cd backend && $(PY) -m scripts.generate_data --out ../data/fixtures/ --scale 0.01

.PHONY: gen-data-full
gen-data-full: ## Generate full ~1M row mock dataset
	cd backend && $(PY) -m scripts.generate_data --out ../data/fixtures/ --scale 1.0

# --- full stack ---

.PHONY: up
up: ## Bring up full stack via Docker Compose
	$(DOCKER) up -d
	@echo "waiting for services to be healthy..."
	@$(DOCKER) ps

.PHONY: down
down: ## Stop all services (preserve volumes)
	$(DOCKER) down

.PHONY: down-clean
down-clean: ## Stop + delete all volumes
	$(DOCKER) down -v

.PHONY: logs
logs: ## Tail logs from all services
	$(DOCKER) logs -f

.PHONY: logs-api
logs-api: ## Tail only API logs
	$(DOCKER) logs -f api

.PHONY: ps
ps: ## Show running services
	$(DOCKER) ps

.PHONY: rebuild
rebuild: ## Rebuild and restart API container
	$(DOCKER) build api && $(DOCKER) up -d api

# --- git helpers ---

.PHONY: status
status: ## Show git status
	git status --short

.PHONY: log
log: ## Show recent commits
	git log --oneline -20

.PHONY: todo
todo: ## Show pending tasks
	@grep -E '^- \[ \]' docs/superpowers/plans/2026-06-06-databuddy-bi-v0.1-plan.md | head -20
