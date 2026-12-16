# Briarhedge — Agent Guide

This file is the canonical guide for every coding agent working on Briarhedge, whichever tool you are. Read these before a structural change:

- Product specification, guarantees and data model: `docs/PRODUCT.md`
- Roadmap and issue map: `docs/ROADMAP.md`
- Stack decision: `docs/adr/0001-async-python-gateway-opa-server-postgresql.md`, and any later ADR under `docs/adr/`
- Branch, commit and pull request conventions: `CONTRIBUTING.md`
- Security invariants and reporting: `SECURITY.md`

## 1. Architecture and Hard Boundaries

Briarhedge is five services under Docker Compose: the gateway (the MCP endpoint), the review service (FastAPI pages), the checker runner, an OPA server and PostgreSQL, plus a replay command that runs on its own. ADR-0001 records why.

- **Gateway:** the only component that calls OPA and the checker runner, and the only writer of operations, action records, stored copies, decisions, review requests and previews.
- **Review service:** the only writer of approvals. It reads review requests and stored copies, and serves the read-only preview listing. It never calls OPA, the checker runner or the MCP endpoint.
- **Checker runner:** the only place where code from the agent's checkout runs. It holds no credential and reaches nothing but the gateway.
- **OPA:** decides from `input` and bundle data only.
- **PostgreSQL:** the only record. The decision log, the preview listing and the governance case export are written from its committed rows.
- **Replay command:** reads a corpus file and two bundle files. It never connects to the database or the gateway.
- **Shared messages:** `checker_response/v1`, `preview_request/v1`, `preview_listing/v1` and `governance_case/v1` live in `groveworklabs/parcel-desk`, pinned by tag. Do not define or change their fields here; propose a change in `parcel-desk`. The pin is `PARCEL_DESK_TAG` and `PARCEL_DESK_COMMIT` in the `Dockerfile`, which builds that tag into the checker runner's image and from which the `Makefile` reads them; move both together, after reading that release's `CHANGELOG.md`, and move the `checker` dependency group in `pyproject.toml` with them. `src/briarhedge/messages.py` reads `checker_response/v1` and `preview_request/v1`.

Ruled out by ADR-0001; each needs a new ADR:

- running the checker, or any code from the checkout, in the gateway's or the review service's process, user, environment or network;
- publishing PostgreSQL, OPA or the checker runner on the host outside the Compose test profile;
- an ORM unit of work, Redis, a message queue, a background worker or a scheduler;
- process memory or MCP sessions as the home of any operation, review or approval;
- the stdio transport;
- an embedded Rego engine (OPA as WASM, `regorus`) in place of the OPA server;
- caching an answer from the checker or OPA;
- a JavaScript build, single-page application or inline script for the review page;
- OPA's own decision logging;
- a second type checker, a synchronous database layer, or a runtime other than Python 3.12+ for Briarhedge's own services.

## 2. Non-Negotiable Invariants

Each invariant keeps a guarantee in `docs/PRODUCT.md` true; the guarantee's number is in brackets.

1. **OPA fails closed.** Treat a non-200 response, a missing result, or a result outside allow, deny and review as an operational error that blocks the action, and record the bundle revision OPA reports with `provenance=true`. Prevents a crashed or misconfigured policy from reading as permission. [1]
2. **The gateway checks the evidence itself.** Write a preview only when the checker answer fetched in that same call is a pass whose patch and evidence digests equal the approval's, checked in Python as well as in policy. Any verdict other than pass denies, including an unrecognised one; a missing or unreadable answer blocks. Never cache a checker or OPA answer. Prevents a permissive policy or a stale answer from writing an unchecked preview. [1]
3. **An approval binds the whole record.** Compare every field of the action record, the policy revision and the expiry at dispatch. A changed digest denies as stale; a new policy revision or a passed expiry voids the approval and opens a new review. Expiry and decision time come from PostgreSQL's clock. Prevents approve-then-change and approvals that outlive their policy. [2]
4. **Dispatch is one transaction, in a fixed order.** Answer a completed or rejected operation from the database first; run the checker with no database connection held; then, in one transaction, insert the operation if new, lock it with `SELECT ... FOR UPDATE`, return the committed preview if one now exists, read `clock_timestamp()`, require the pass and digests, ask OPA, and insert the preview that references the approval. Never write a preview anywhere else. Prevents double writes and approvals consumed without an effect. [1, 2, 3]
5. **Retries never write twice.** Keep the unique constraints on operation ID, on the preview's operation ID and on the preview's approval reference, and the partial unique index of one open review per operation. A retry of a completed operation returns the existing preview's ID after OPA allows reading its receipt, without running the checker; a rejected operation returns its rejection. Prevents duplicate previews after lost responses and concurrent retries. [3]
6. **Identity comes only from the verified credential.** Read the principal from the token the SDK's `TokenVerifier` verified, never from tool arguments, `clientInfo` or the connection. No tool parameter carries a digest, verdict, diff, path or identity, and each operation is refused to any principal but its own. Prevents an agent from naming itself, its evidence or another agent's operation. [4]
7. **Agents and reviewers never share a door.** Agent tokens work only at the gateway and reviewer sign-in only at the review service; the two connect as different database roles, and only the review service's role can insert approvals. Keep the review page's CSRF token, `SameSite=Strict` cookie, `Host` and `Origin` checks, `script-src 'none'` policy and autoescaping. Prevents an agent, or a diff it wrote, from approving its own request. [4]
8. **Agent code runs only in the checker runner.** The runner mounts the checkout read-only, writes only to a fresh temporary directory, runs with an empty environment apart from configured variables, holds no credential and reaches only the gateway. Prevents patched code from reading the gateway's credentials or reaching the database. [1, 4]
9. **Policy is deterministic.** Rego reads only `input` and bundle data; the capabilities file keeps `http.send`, `time.now_ns` and every other non-deterministic built-in out; the decision time arrives in `input`. Prevents a replay from disagreeing with the decision it replays. [5]
10. **Replay is read-only.** The replay command opens no database or gateway connection and writes only its report. Prevents a simulation from creating previews, reviews or decisions. [5]
11. **Logs and exports come from committed rows through allowlists.** Write the decision log and the governance case export only from committed rows, through models whose fields are identifiers, outcome codes, digests, times and durations. Never log patch text, test output, checker messages, receipt contents, prompts or credentials. Prevents a log that disagrees with the database or leaks what the agent wrote. [6]
12. **Credentials are stored only as hashes.** Agent tokens as SHA-256 hashes and the reviewer's password as a `hashlib.scrypt` hash; configuration holding a plain-text credential, or one identity as both agent and reviewer, fails to load. Prevents an agent that can read the configuration from approving. [4]

## 3. Stack Discipline

- **Generated files:** `uv.lock` is written by uv and never edited by hand. Alembic migrations may start from autogenerate but are reviewed and committed as source; `alembic check` must report no drift. The policy bundle, and the capabilities file generated from the pinned OPA, are built from `policy/` by the `Dockerfile` and never committed; the bundle's revision is the git tree hash of `policy/`, which the `Dockerfile` computes. The `opa test` cases generated from the expectation table are written to `build/` and never committed.
- **Migrations:** never edit a merged migration or change its revision identifier; follow it with a new one. Every migration applies to an empty database, and its downgrade is tested. Revisions are numbered in order (`uv run alembic revision --autogenerate --rev-id 0002 -m ...`, against a database at the previous head) and reviewed before commit. Roles and grants are written by hand in the migration that needs them; `tests/test_schema.py` lists every privilege each role holds.
- **Concurrency:** Briarhedge's services are asyncio throughout. Never make a blocking call on the event loop; run the checker and `opa eval` as awaited subprocesses.
- **Timeouts and resources:** every call to OPA, the checker runner and the checker command has a timeout, and a timeout blocks the action. Every database connection is released on every path, errors included, and none is held while the checker runs.
- **Transactions:** use SQLAlchemy Core with explicit transactions; every write is a statement you can point to.
- **MCP:** keep MCP SDK types in the one module that serves the endpoint, and pin the SDK's minor version.
- **Verification before pushing:** the host needs only uv and Docker, which runs PostgreSQL, OPA and Regal; `make browsers` downloads Playwright's headless Chromium into `.playwright/` inside the repository. Copy `.env.example` to `.env` and set its password once, then run all five:
  - `make lint`: `uv lock --check`, `ruff format --check`, `ruff check`, `mypy` (strict), zizmor, `opa fmt --fail`, `opa check --strict` with the capabilities file, and `regal lint`;
  - `make test`: pytest (strict, warnings as errors), including the review page's Playwright test, `parcel-desk`'s schema test from a clone of the pinned tag in `.parcel-desk/`, then `alembic upgrade head` and `alembic check`, against PostgreSQL and OPA from the Compose test profile;
  - `make policy-test`: `opa test --fail-on-empty` with a coverage threshold of 100%, over the policy's own tests and one case generated from each row of `expectations/decision-table.csv` that OPA decides;
  - `make build`: the policy bundle, inside the OPA image, and the Briarhedge image;
  - `make audit`: pip-audit over `uv export --locked`.

  `make format` rewrites Python and Rego in place. `docker compose up` runs the five services, after the one-shot `credentials` and `setup` services make the stack's credentials, migrate and write its configuration; `make demo` runs the scripted demo. `make test` starts the test profile's PostgreSQL and OPA on loopback itself.
- **CodeQL** analyses the Python code and the workflows. It has no Rego support, so `opa check --strict` and Regal stand in for it on `policy/`.

## 4. Git, Branch and Pull Request Workflow

- Never push to `main`; every change lands through a pull request, as the `Protect main` ruleset enforces.
- All work toward `v1.0.0` sits in the `v1.0.0` milestone, with one epic per phase and the sub-issues under their epics.
- Each sub-issue owns one branch, named `<type>/<issue-number>-<short-kebab-summary>`. No branch carries work for two issues.
- Each pull request addresses exactly one sub-issue. The pull request that completes it uses `Closes #<number>`; when a sub-issue needs a second pull request, the earlier one uses `Refs #<number>`.
- A branch without an issue number is only for a small maintenance or documentation change that has no sub-issue, and its pull request closes no issue.
- Branch names are lowercase and use a prefix from `CONTRIBUTING.md`; pull request titles follow Conventional Commits with a type from `CONTRIBUTING.md`, using an area name (`gateway`, `policy`, `evidence`, `review`, `audit`, `trio`, `devops`) as the scope. The `PR Conventions` check enforces the format.
- The required checks of `Protect main` are `PR Conventions`, `Secret scan`, `Lint`, `Test (Python 3.12)`, `Test (Python 3.15)`, `Policy test`, `Build` and `Audit`. Rename a CI job only in step with the ruleset, or every merge blocks.
- Never commit secrets, a real environment file or real personal data. The secret scan and push protection catch mistakes; they do not replace care.
