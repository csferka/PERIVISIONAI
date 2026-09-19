.PHONY: up down infra migrate seed seed-reset api-dev worker-dev web-dev web-build web-check test lint

PY := backend/.venv/bin/python

up:
	docker compose up -d --build

down:
	docker compose down

# Only the data services, for running the API on the host.
infra:
	docker compose up -d postgres redis minio

migrate:
	cd backend && .venv/bin/alembic upgrade head

seed:
	cd backend && .venv/bin/python -m app.seed

# Wipe and reload — run before each demo rehearsal and on demo morning.
seed-reset:
	cd backend && .venv/bin/python -m app.seed --reset

api-dev:
	cd backend && .venv/bin/uvicorn app.main:app --reload --port 8080

# Background jobs (LLM explanation, push, 30-min Red reminder) on the host.
# The env var stops macOS from killing rq's forked job process (objc fork-safety crash);
# it is ignored on Linux.
worker-dev:
	cd backend && OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES .venv/bin/rq worker --with-scheduler --url redis://localhost:6380/0 perinatal

test:
	cd backend && .venv/bin/pytest

lint:
	cd backend && .venv/bin/ruff check app tests && .venv/bin/ruff format --check app tests

web-dev:
	cd web && npm run dev

web-build:
	cd web && npm run build

# Type-check + lint the dashboard.
web-check:
	cd web && npx tsc --noEmit && npx eslint .
