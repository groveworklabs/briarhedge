# Briarhedge's development commands. Docker runs PostgreSQL, OPA and Regal, so
# the host needs only uv and Docker.

# bash for pipefail in `audit`; set there, not in .SHELLFLAGS, which the
# GNU make 3.81 that macOS ships ignores.
SHELL := bash

# Compose reads .env itself; the tests need its password too (see .env.example).
-include .env
export POSTGRES_PASSWORD

OPA := docker compose run --rm --build --quiet-build opa-cli
REGAL := docker compose run --rm --build --quiet-build regal
AUDIT := uv run pip-audit --require-hashes --disable-pip --progress-spinner off -r /dev/stdin

.PHONY: setup lint format test test-services policy-test build audit

setup:
	uv sync --locked

lint:
	uv lock --check
	uv run ruff format --check
	uv run ruff check
	uv run mypy
	uv run zizmor .
	$(OPA) fmt --list --fail policy
	$(OPA) check --strict --capabilities /capabilities.json policy
	$(REGAL) lint policy

format:
	uv run ruff format
	uv run ruff check --fix
	$(OPA) fmt --write policy

# Runs against PostgreSQL and OPA from the Compose test profile.
test: export BRIARHEDGE_DATABASE_URL = postgresql+psycopg://postgres:$(POSTGRES_PASSWORD)@127.0.0.1:55432/postgres
test: test-services
	uv run pytest
	uv run alembic upgrade head
	uv run alembic check

test-services:
	docker compose --profile test up --build --quiet-build --detach --wait postgres-test opa-test

policy-test:
	$(OPA) test --fail-on-empty --coverage --threshold 100 policy

# Builds the policy bundle into the OPA image, and the Briarhedge image.
build:
	docker compose build

# pipefail, so a stale lock that stops `uv export` cannot pass as a clean audit.
audit:
	set -o pipefail; uv export --locked --all-groups --no-emit-project | $(AUDIT)
