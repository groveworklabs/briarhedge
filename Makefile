# Briarhedge's development commands. Docker runs PostgreSQL, OPA and Regal, so
# the host needs only uv and Docker.

# bash for pipefail in `audit`; set there, not in .SHELLFLAGS, which the
# GNU make 3.81 that macOS ships ignores.
SHELL := bash

# Compose reads .env itself; the tests need its password too (see .env.example).
-include .env
export POSTGRES_PASSWORD

# The pinned parcel-desk release: its tag and the commit the tag names, read from
# the Dockerfile, which also builds them into the checker runner's image.
PARCEL_DESK_TAG := $(shell sed -n 's/^ARG PARCEL_DESK_TAG=//p' Dockerfile)
PARCEL_DESK_COMMIT := $(shell sed -n 's/^ARG PARCEL_DESK_COMMIT=//p' Dockerfile)

OPA := docker compose run --rm --build --quiet-build opa-cli
REGAL := docker compose run --rm --build --quiet-build regal
AUDIT := uv run pip-audit --require-hashes --disable-pip --progress-spinner off -r /dev/stdin

.PHONY: setup browsers demo restarts reviewer-password agent-token lint format test test-services parcel-desk policy-test build audit

setup:
	uv sync --locked
	$(MAKE) browsers

# Playwright's headless Chromium, kept inside the repository (gitignored).
export PLAYWRIGHT_BROWSERS_PATH := $(CURDIR)/.playwright
browsers:
	uv run playwright install --only-shell chromium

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
test: test-services parcel-desk browsers
	uv run pytest
	uv run python -m pytest .parcel-desk/contract/tests
	uv run alembic upgrade head
	uv run alembic check

test-services:
	docker compose --profile test up --build --quiet-build --detach --wait postgres-test opa-test

# A clean clone of the pinned tag, outside any agent's checkout. Fails if the tag
# no longer names the pinned commit, or the clone is older than the pin.
parcel-desk:
	test -d .parcel-desk || git -c advice.detachedHead=false clone --quiet --depth 1 --branch $(PARCEL_DESK_TAG) https://github.com/groveworklabs/parcel-desk.git .parcel-desk
	@test "$$(git -C .parcel-desk rev-parse HEAD)" = $(PARCEL_DESK_COMMIT) || \
	  { echo ".parcel-desk is not at $(PARCEL_DESK_COMMIT); if the pin moved, delete it and rerun" >&2; exit 1; }
	@test -z "$$(git -C .parcel-desk status --porcelain)" || { echo ".parcel-desk has local changes" >&2; exit 1; }

# The policy's own tests, and one generated case per row of the expectation table.
policy-test:
	uv run python expectations/opa_tests.py build/policy-tests/expectations_test.rego
	$(OPA) test --fail-on-empty --coverage --threshold 100 policy build/policy-tests

# Builds the policy bundle into the OPA image, and the Briarhedge image.
build:
	docker compose build

# pipefail, so a stale lock that stops `uv export` cannot pass as a clean audit.
audit:
	set -o pipefail; uv export --locked --all-groups --no-emit-project | $(AUDIT)

# The scripted demo on a fresh database: the stack is taken down and
# PostgreSQL's volume emptied first. Credentials stay until `down --volumes`.
demo:
	docker compose --profile demo down
	docker compose down --volumes postgres
	docker compose --profile demo build
	docker compose --profile demo run --rm demo
	docker compose --profile demo run --rm --no-deps decision-log

# Pending reviews survive a restart of every service: starts the stack, then
# restarts its services under open reviews, through the published ports.
restarts:
	docker compose up --build --quiet-build --detach --wait gateway review checker-runner
	BRIARHEDGE_STACK=1 uv run pytest tests/test_restarts.py

# This stack's reviewer password and agent token, read from their volume.
reviewer-password:
	@docker compose run --rm --no-deps --quiet-pull --entrypoint cat setup /run/briarhedge/demo/reviewer_password; echo
agent-token:
	@docker compose run --rm --no-deps --quiet-pull --entrypoint cat setup /run/briarhedge/demo/agent_token; echo
