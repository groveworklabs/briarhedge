# ADR-0001: An async Python gateway and review service, an OPA server, and PostgreSQL

- **Status:** Accepted
- **Date:** 2026-12-15
- **Decision makers:** `edward-sf` (owner)

## Context

Briarhedge is a gateway between a coding agent and its actions on a pinned copy of the shared Parcel Desk application. Over MCP it offers three tools, `read_receipt`, `check_patch` and `publish_preview`. Open Policy Agent decides each call. A receipt preview waits for a separate reviewer, whose approval is bound to the exact action and consumed when the preview is written. Its guarantees are in `docs/PRODUCT.md`.

### What the brief proposed

The brief's stack table proposed:

| Layer | Proposal |
| :--- | :--- |
| Agent interface | "Official Python MCP SDK with typed tool schemas" |
| Review UI | "FastAPI, Pydantic and server-rendered HTML" |
| Decisions | "OPA sidecar and Rego policies with table-driven tests" |
| State | "PostgreSQL, SQLAlchemy and Alembic" |
| Verification | "OPA tests, pytest, Playwright and Docker Compose" |
| Audit | "Structured events with run and decision IDs" |

It also asked the gateway to "Map authenticated sessions to principals at the host", to run "OPA, PostgreSQL and the local application through Docker Compose", and to "Bind the demo to loopback".

### Constraints

**Fixed by the owner,** in the brief, the flagship build guide and the confirmed playback:

- The showcased stack: OPA with Rego for decisions, FastAPI with server-rendered HTML for the review page, the official Python MCP SDK for the agent interface, PostgreSQL for state.
- The gateway obtains evidence itself through a configured checker. The agent names a project and an operation and never supplies a digest, verdict, diff or path.
- Approval never dispatches. The caller repeats `publish_preview` under the same operation ID, and that call revalidates and dispatches. The gateway never calls the client and resumes no workflow.
- Approval is consumed and the preview inserted in one PostgreSQL transaction. A missing, malformed or unavailable policy or checker response blocks the action and leaves the approval unconsumed. An unrecognised verdict denies, as the build guide's contract table says.
- The gateway publishes a read-only preview listing, which is not an agent tool.
- Identity comes from authentication at the host and from reviewed configuration, never from agent-supplied arguments. There is no identity provider.
- Briarhedge pins a tag of `parcel-desk` and uses its application. The five shared messages live there; Briarhedge decides `checker_response/v1` and `preview_request/v1`, and Twinseed decides `preview_listing/v1` and `governance_case/v1`. Their fields are not settled here.
- No schema is frozen until Twinseed's six cases pass against the real adapters. Briarhedge is released first in the trio.
- Zero-cost local operation: Docker Compose, loopback, a scripted MCP client, disposable data and credentials. MIT license.

**Open, settled here:** the libraries behind the stack (database access, migrations, testing, templating); how the policy bundle is packaged, versioned and tested; the Python, MCP and PostgreSQL versions and the MCP transport; and how "authenticated sessions" applies to the current MCP specification. Week estimates are settled in the roadmap.

### Peers reviewed

Each peer decides an agent's or a pipeline's action by policy, holds it for a person, or binds an approval to an exact artefact and checks it again before it runs.

| Peer | Link | Stack | What it tells us |
| :--- | :--- | :--- | :--- |
| Atlantis | [runatlantis.io docs](https://www.runatlantis.io/docs/policy-checking.html) | Go; BoltDB or Redis; one replica | Rego policy (Conftest) plus human approval before apply. Its approvals were not tied to the plan they approved ([command requirements](https://www.runatlantis.io/docs/command-requirements.html), [GHSA-5vwh-xc92-8h64](https://github.com/runatlantis/atlantis/security/advisories/GHSA-5vwh-xc92-8h64)); the fixes hash the plan file ([v0.49.0](https://github.com/runatlantis/atlantis/releases/tag/v0.49.0)) and recheck head and hash under the apply lock before the effect and before the database write ([PR #6605](https://github.com/runatlantis/atlantis/pull/6605)). Its security page warns that the checked change runs code during `plan` ([security](https://www.runatlantis.io/docs/security.html)). |
| IBM ContextForge | [mcp-context-forge](https://github.com/IBM/mcp-context-forge) | Python, FastAPI, SQLAlchemy 2, Alembic, psycopg 3, PostgreSQL, Redis, MCP SDK 2 | The production Python MCP gateway runs the brief's libraries. OPA is a plugin; no human approval yet, and users ask for digest-bound, single-use approval ([#5437](https://github.com/IBM/mcp-context-forge/issues/5437)). In-memory worker state broke under several workers ([#5740](https://github.com/IBM/mcp-context-forge/issues/5740)); a renamed Alembic revision broke existing databases ([#5186](https://github.com/IBM/mcp-context-forge/issues/5186)). |
| agentgateway | [agentgateway](https://github.com/agentgateway/agentgateway) | Rust; CEL rules; JWT; Envoy ext_authz to OPA | Authorization rules cannot see tool arguments ([MCP authorization](https://agentgateway.dev/docs/standalone/latest/documentation/configuration/security/authorization/mcp-authz/)). A session opened on a deny-all route was reused on a permissive one ([GHSA-mvgg-jvj2-4frq](https://github.com/agentgateway/agentgateway/security/advisories/GHSA-mvgg-jvj2-4frq)), and a malformed request skipped authorization ([GHSA-qm3r-hhvc-62cp](https://github.com/agentgateway/agentgateway/security/advisories/GHSA-qm3r-hhvc-62cp)). |
| Docker MCP Gateway | [Docker MCP access controls](https://docs.docker.com/ai/sandboxes/governance/access-controls/mcp/) | Go gateway; Cedar in Docker Desktop (closed) | Each approval-gated call needs a new confirmation, bound by digest to the evaluated request and re-evaluated. The confirmation goes to the same client, so it "doesn't create administrator approval or separation of duties". |
| Microsoft Agent Framework | [Tool approval](https://learn.microsoft.com/en-us/agent-framework/agents/tools/tool-approval) | C#, Python, Go library | A response authorises a call only if it matches a recorded pending request; changed arguments need a new request or fail closed. Unlisted MCP tools default to no approval ([local MCP tools](https://learn.microsoft.com/en-us/agent-framework/agents/tools/local-mcp-tools)). |

Two questions earlier research left open were settled from primary sources:

- **Prior art.** Open-source MCP gateways already pair OPA with held approvals: [arbitus](https://github.com/harbefas/arbitus) (Rust, embedded Rego, approvals held in memory with the raw arguments and no digest, nothing re-evaluated after approval) and [agentic-governance-gateway](https://github.com/TH07008/agentic-governance-gateway) (TypeScript, OPA as WASM, a non-canonical hash compared at execution, approval not consumed). Replay from OPA decision logs exists as [policy content](https://github.com/Ravi041/mcp-policy-library), and Atlantis, outside MCP, already fetches its own evidence, hashes the stored plan, requires another approver and rechecks under a lock. Among the MCP gateways opened, none combines gateway-fetched evidence, a reviewer separate from the requesting client, binding to the digests of a stored copy and the policy revision, a fresh check at dispatch, and consumption in the effect's transaction. The search was by keyword, so the documents claim that combination for MCP, with the peers named, and no single part of it.
- **Sessions.** MCP 2026-07-28 is the current revision ([versioning](https://modelcontextprotocol.io/specification/versioning)) and removed "protocol-level sessions and the Mcp-Session-Id header" ([changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)). Over HTTP, authorization "MUST be included in every HTTP request" ([authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)), and cross-call state is keyed to the user derived from the verified token ([security best practices](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices)).

### Problems found in the brief's proposal

1. **"Map authenticated sessions to principals" has no protocol session to map.** The current revision removed them. ContextForge's dead-worker failure ([#5485](https://github.com/IBM/mcp-context-forge/issues/5485)) and agentgateway's session reuse across routes show what session-held state costs a gateway. The principal must come from the credential on each request, and operations must be keyed to that principal, not to a connection.
2. **The checks run code the agent wrote.** The bundled checker imports the patched application, so a checker run inside the gateway would run agent code with the gateway's credentials and its route to the database and OPA. Atlantis warns of the same thing for `plan`. The brief places no boundary around the checker.
3. **The libraries leave the transaction's shape open.** "SQLAlchemy" can mean an ORM unit of work that issues writes when it flushes. Guarantees 1 to 3 need one explicit transaction that locks the operation, rechecks and inserts, in that order, which Atlantis's fix shows is where the recheck belongs. The brief also names no entity for an operation, only for its preview.
4. **"OPA sidecar" does not say how the policy revision is known.** A decision must record the revision OPA actually evaluated. OPA reports it per query with `provenance=true` from the bundle's `.manifest` ([REST API](https://www.openpolicyagent.org/docs/rest-api), [bundles](https://www.openpolicyagent.org/docs/management-bundles)), so policies must ship as a built bundle with a revision, not as loose files.
5. **OPA leaves failure handling to the caller.** Fail-closed "is entirely the responsibility of the software asking OPA", and an undefined decision returns 200 with no result ([operations](https://www.openpolicyagent.org/docs/operations), [integration](https://www.openpolicyagent.org/docs/integration)). A gateway that treated a 200 as a decision would fail open; agentgateway's deny rule that cannot be evaluated "denies nothing".
6. **A log written beside the database can disagree with it.** "Structured events" and a JSON Lines decision log, written separately from the transaction, would show a dispatch that rolled back or miss one that committed after a crash.
7. **Replay has no built-in tool.** Open-source OPA has no comparison of two policy versions; `opa eval` with a bundle and JSON output is the building block ([CLI](https://www.openpolicyagent.org/docs/cli)).

No problem was found with FastAPI, Pydantic and server-rendered HTML, with PostgreSQL, Alembic or Playwright, or with Docker Compose. The peers support each.

## Decision

The stack by component. The guarantees cited are those in `docs/PRODUCT.md`.

**Runtime**

- **Python 3.12 or later, tested on 3.12 and 3.15.** The SDK, FastAPI and SQLAlchemy 2.1 need 3.11, but 3.11 loses security fixes in October 2027, near the trio's `v1.0.0`; 3.12 is supported until October 2028 ([Python versions](https://devguide.python.org/versions/)), as ContextForge and `parcel-desk` require.
- **One concurrency model, asyncio,** in the gateway and the review service. The MCP SDK and FastAPI are ASGI frameworks and the database layer below is async, so no blocking call runs beside the event loop. The checker and `opa eval` are separate processes, awaited as subprocesses.
- **uv with a committed lock file,** installed with `--locked` ([uv sync](https://docs.astral.sh/uv/concepts/projects/sync/)).

**Agent interface**

- **The official MCP SDK, `mcp` 2.x, serving revision 2026-07-28 over Streamable HTTP.** v2 is the line that supports the current revision ([What's new](https://py.sdk.modelcontextprotocol.io/whats-new/)). The SDK's DNS-rebinding protection validates `Origin` and limits hosts to localhost by default ([ASGI](https://py.sdk.modelcontextprotocol.io/run/asgi/)), as the transport requires ([Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)).
- **Each request carries a bearer token,** verified by the SDK's `TokenVerifier` against SHA-256 hashes in reviewed configuration and mapped to one principal ([SDK authorization](https://py.sdk.modelcontextprotocol.io/run/authorization/)). Tools read the principal from the verified token, never from arguments or `clientInfo` (guarantee 4), and each operation is bound to its principal and refused to any other, as the specification's handle guidance requires.
- **A pending review is an ordinary tool result,** and the caller repeats the call under the same operation ID, as the owner fixed. TrueFoundry's gateway uses the same pending-then-retry pattern ([MCP tool approval](https://www.truefoundry.com/docs/ai-gateway/mcp/mcp-tool-approval)). Every answer is a `preview_request/v1` answer as `parcel-desk` records it.
- **A retry of a completed operation** is answered from the database with the existing preview's ID, after OPA allows the caller to read that operation's receipt, as the brief's decision table says. No checker runs for it (guarantee 3).
- **The MCP layer is one module.** The SDK's 2.0 migration cost ContextForge an estimated 11–16 weeks ([#5559](https://github.com/IBM/mcp-context-forge/issues/5559)); keeping SDK types out of the domain code bounds that cost when the 2027-03-30 revision arrives.

**Review service**

- **FastAPI with Jinja2 templates** ([templates](https://fastapi.tiangolo.com/advanced/templates/)), server-rendered HTML forms, autoescaping on and tested, and no JavaScript build.
- **A separate process on its own loopback port.** The agent's tools and the reviewer's routes share no listener, no credential and no database role (guarantee 4).
- **Sign-in:** the reviewer signs in through a form against a password hash in reviewed configuration, using the standard library's `hashlib.scrypt`. The session cookie is `HttpOnly` and `SameSite=Strict`; every form carries a CSRF token; requests are refused unless `Host` and `Origin` name the loopback address; responses carry a Content Security Policy of `script-src 'none'`, because the diff on the page is text the agent wrote. Configuration that names one identity as both an agent principal and a reviewer fails to load.
- **It also serves the read-only preview listing** as `preview_listing/v1`, from committed rows.

**Decisions**

- **An OPA 1.x server (`opa run --server`) beside the gateway, loading one built bundle.** It is OPA's recommended deployment ([integration](https://www.openpolicyagent.org/docs/integration)) and the brief's "OPA sidecar". It listens only on the network it shares with the gateway.
- **The bundle holds the Rego rules (Rego v1) and the reviewed membership and capability data.** It is built with `opa build --revision`, where the revision is the git tree hash of the policy directory, so the policy revision identifies rules and data exactly and replay is reproducible from the bundle file alone. A new bundle is activated by replacing the file, which OPA reloads with `--watch` ([CLI](https://www.openpolicyagent.org/docs/cli)); that is how the release gate replaces the policy during a review.
- **The gateway queries `POST /v1/data/<path>` with `provenance=true` and records the reported bundle revision as the decision's policy revision.** A non-200 response, a missing result, or a result outside allow, deny and review blocks the action as an operational error (guarantee 1). A revision other than the approval's voids the approval, and the operation goes back to review (guarantee 2). Readiness is `GET /health?bundles=true`.
- **Policies take everything from a versioned `input` and the bundle's data.** The gateway supplies the principal, the action record, the evidence verdict and digests, the approval's state, and the decision time read from the database clock. A capabilities file passed to `opa build` and `opa check` removes `http.send`, `time.now_ns` and every other non-deterministic built-in ([CLI](https://www.openpolicyagent.org/docs/cli)), so a decision depends only on its recorded input and bundle (guarantee 5).
- **The gateway checks the pass and the digests in its own code as well,** so a permissive policy alone can never write a preview (guarantee 1).
- **OPA's own decision logging stays off.** Its log carries the full input ([decision logs](https://www.openpolicyagent.org/docs/management-decision-logs)), which guarantee 6 forbids.

**State**

- **PostgreSQL 18,** supported until November 2030 ([versioning](https://www.postgresql.org/support/versioning/)), pinned by image digest in Compose.
- **SQLAlchemy 2.1 Core with an async engine on psycopg 3,** SQLAlchemy 2.1's default PostgreSQL driver ([PostgreSQL dialect](https://docs.sqlalchemy.org/en/21/dialects/postgresql.html)). Core rather than the ORM, so every write is an explicit statement in an explicit transaction.
- **An operation is an entity** with a unique operation ID, its principal, project, environment and first digests, and its state: open, completed or rejected. A partial unique index allows one open review per operation.
- **The dispatch:**
  1. Answer a completed or rejected operation from the database, before any check.
  2. Run the checker, holding no database connection.
  3. In one transaction at Read Committed: insert the operation if new (`ON CONFLICT DO NOTHING`), lock it with `SELECT ... FOR UPDATE`, return the committed preview if one now exists, read the decision time with `clock_timestamp()`, require a pass with identical digests, ask OPA, then insert the preview that references the approval, open or return the review, or record the denial. Commit.

  Concurrent retries wait on the lock and then find the committed preview ([transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html)). Unique constraints on the preview's operation ID and approval reference make a second preview, or a second use of an approval, impossible to commit (guarantees 1–3). The preview's reference is the record that the approval was consumed; there is no separate flag to keep in step.
- **Two database roles.** The gateway's role cannot insert approvals; the review service's role can insert approvals and read what a reviewer needs. Neither can update or delete action records, stored copies, decisions, approvals or previews (guarantee 4). Migrations run as a third, owning role.
- **One clock.** Decision times, expiry and reviewer actions all use PostgreSQL's clock.
- **Alembic migrations.** Revision identifiers never change once merged (ContextForge #5186). CI applies every migration to an empty database, round-trips the newest one, and runs `alembic check` ([autogenerate](https://alembic.sqlalchemy.org/en/latest/autogenerate.html)).
- **No other store.** Operations, reviews and approvals live only in PostgreSQL, never in process memory; no Redis, queue or scheduler. Expiry is computed from stored timestamps when a call or a reviewer reads a review, so nothing needs to sweep.

**Evidence**

- **A checker runner,** a small service from the same image, runs the configured checker command (an argument list, no shell) in the configured checkout and returns its output. It has the checkout mounted read-only, a fresh temporary directory per run, an empty environment apart from configured variables, no credentials, and a network shared only with the gateway; Python checks run with bytecode writing and pytest's cache off, so a check cannot change the files it checks. It runs one check per checkout at a time and enforces a timeout; a timeout or crash blocks the action.
- **Its answer is read as `checker_response/v1` at the pinned `parcel-desk` tag.** Unknown fields are ignored; any verdict but pass denies, including an unrecognised one; an answer that cannot be read as the message, or is missing, blocks. The reader is tested against the tag's examples and cases file, and these documents restate none of its fields.
- **The bundled checker** runs the nickname fixture's receipt check from the harness's own clone of the pinned tag against the agent's checkout, and reads its JUnit XML (pytest `xunit2`, as `parcel-desk` settled). For Latticevine, the runner runs the verifier's status command wherever its ledger is; the integration phase settles that placement, and the gateway reaches every runner the same way.

**Logs, corpus and replay**

- **PostgreSQL is the only record.** The JSON Lines decision log and the `governance_case/v1` export are written from committed rows, through models whose fields are an allowlist of identifiers, outcome codes, digests, times and durations (guarantee 6). The export is keyed by operation ID; run and task IDs appear when a caller supplies them, as Twinseed's message allows.
- **Policy corpus:** complete synthetic policy inputs in their own JSON Lines file, recorded only when corpus recording is switched on and never derived from the decision log.
- **Replay:** a command that evaluates the whole corpus once per bundle with `opa eval -b` ([CLI](https://www.openpolicyagent.org/docs/cli)), using the `opa` binary of the server's pinned version (from the same image, or OPA's release binary), and writes a report separating newly permitted actions, new restrictions and changed reason text. It opens no database connection (guarantee 5). CI runs it on every policy change against the bundle on `main`, keeps the report as an artifact, and flags newly permitted actions for review.

**Testing**

- **pytest** in strict mode with warnings as errors ([reference](https://docs.pytest.org/en/stable/reference/reference.html)), with async tests through AnyIO's pytest plugin, which the SDK and Starlette already depend on.
- **Real PostgreSQL and a real OPA server in tests,** started by the same Compose file as the demo under a test profile that alone publishes their ports on loopback, because the guarantees are about concurrent transactions and live policy answers.
- **Playwright** through pytest-playwright for the reviewer's flow, including sign-in, CSRF and escaping of a hostile diff ([test runners](https://playwright.dev/python/docs/test-runners)), as ContextForge tests its pages.
- **Rego:** table-driven `opa test` cases with `--fail-on-empty` and a coverage threshold, `opa check --strict` with the capabilities file, `opa fmt --fail`, and the Regal linter ([policy testing](https://www.openpolicyagent.org/docs/policy-testing), [Regal](https://github.com/open-policy-agent/regal)). The release gate's expectation table of at least 100 combinations is a data file kept apart from the policy, and runs through both `opa test` and the gateway end to end.
- **Static checks:** ruff for formatting and lint, mypy in strict mode.

**Packaging and delivery**

- **One Python package with one entry point per role:** gateway, review service, checker runner, replay, export and the bundled checker. One container image, built for amd64 and arm64, runs the three Python services; it is published to the GitHub Container Registry and referenced by digest in the Compose files.
- **Docker Compose** runs PostgreSQL, OPA, the checker runner, the gateway and the review service on separate internal networks. Only the gateway and the review service publish ports, both on 127.0.0.1. A demo profile runs the scripted MCP client in a container, so a clean install needs only Docker.
- **`parcel-desk` is pinned by tag and commit.** The harness's clone, outside the agent's checkout, runs the shared schema test and the fixture's checks; the agent's checkout is `git archive <tag>:app`, as `parcel-desk` settled, mounted read-only into the checker runner.

**What this decision rules out**

- Agent-written code, the checker included, running in the gateway's process, user, environment or network.
- Publishing PostgreSQL, OPA or the checker runner on the host outside the test profile.
- An ORM unit of work, or any write outside an explicit transaction.
- Redis, a message queue, a background worker or a scheduler.
- Process memory or protocol sessions as the home of any operation, review or approval.
- The stdio transport, which cannot carry a per-request credential.
- An embedded Rego engine (OPA as WASM, `regorus`) in place of the OPA server.
- `http.send`, `time.now_ns` or any other non-deterministic built-in in Rego.
- Caching an answer from the checker or OPA.
- A tool parameter that carries a digest, verdict, diff, path or identity.
- A credential stored in plain text in configuration.
- A JavaScript build, single-page application or inline script for the review page.
- OPA's own decision logging, any log written outside the committed rows, and any log field outside the allowlist.

## Alternatives considered

- **The brief's proposal as written.** Kept: the official MCP SDK, FastAPI with Pydantic and server-rendered HTML, an OPA sidecar with table-driven Rego tests, PostgreSQL with SQLAlchemy and Alembic, pytest, Playwright and Docker Compose. ContextForge runs the same libraries in production, and OPA's REST, bundle and provenance features supply the policy revision. Changed: per-request bearer tokens replace session mapping, because the current specification has no sessions; the checker runs in its own service, because it runs agent code; SQLAlchemy is used through Core in one explicit dispatch transaction around an operation entity; the decision log is written from the database; replay is built on `opa eval`, because OPA has no comparison tool.
- **Cedar** (Docker, AWS AgentCore). Most documented MCP gateways with approval use it. Not weighed further: the owner fixed OPA and Rego as the showcased decision engine.
- **An embedded Rego engine** (arbitus's `regorus`, agentic-governance-gateway's OPA WASM). Not chosen: it is not OPA's own evaluator, reports no bundle revision with each decision, and would replace the sidecar the owner chose.
- **The checker as a subprocess of the gateway.** Simpler, one service fewer. Not chosen: the check imports the agent's code, which would then run with the gateway's credentials and network.
- **A container per check** (a Docker-in-Docker or socket-mounted runner). Stronger isolation. Not chosen for `v1.0.0`: it needs the Docker socket or a privileged container, which is a larger hole than it closes. It is a horizon.
- **Pending review through the MCP tasks extension, or an `input_required` result.** Not chosen: the Python SDK has not implemented the tasks extension ([What's new](https://py.sdk.modelcontextprotocol.io/whats-new/)), and `input_required` hands the client a state the server must treat as attacker-controlled ([MRTR](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/mrtr)). The owner's repeat-call design needs neither. Tasks are a horizon.
- **Approval by elicitation to the agent's own client** (Docker; ContextForge's direction in [#5574](https://github.com/IBM/mcp-context-forge/issues/5574)). Not chosen: the requester's client would be the approval surface, which is not a separate reviewer.
- **Mounting the MCP endpoint inside the FastAPI application,** as the SDK documents and ContextForge does. Not chosen: agent and reviewer would share a listener and a database role, and their separation would depend on routing code rather than on two processes with two credentials and two roles.
- **Serializable transactions with retry** instead of a lock on the operation row. Workable now that the checker runs outside the transaction. Not chosen: every write for one operation already serialises on its row, nothing reads across operations in a way that needs more, and a lock needs no retry loop.
- **psycopg 3 with plain SQL migrations,** as `parcel-desk` does with SQLite. Not chosen: Alembic gives a drift check against the table definitions and tested downgrades, which a PostgreSQL schema that changes across the roadmap needs.
- **testcontainers for test databases.** Not chosen: its PostgreSQL module defaults to psycopg2 and `postgres:latest` ([docs](https://testcontainers-python.readthedocs.io/en/latest/community/postgres.html)), and Compose already defines the services.
- **pyright in strict mode,** as the MCP SDK uses. Not chosen: mypy strict is already the portfolio's checker in `parcel-desk`, and two type checkers would disagree across the trio.
- **A synchronous database layer.** Not chosen: it would put blocking calls inside two async frameworks.

## Consequences

The decision buys guarantees that hold under concurrency, restarts and a hostile diff, at the cost of five services where a demo could run one.

### Positive

- Every guarantee in `docs/PRODUCT.md` has an enforcing component: the fail-closed OPA client and the gateway's own pass check for guarantee 1; the action record, the operation entity, the dispatch transaction and the unique constraints for guarantees 2 and 3; the token verifier, the parameterless tools, the separate review service and the two database roles for guarantee 4; the database-free replay command and the capabilities file for guarantee 5; the allowlisted models over committed rows for guarantee 6.
- Pending reviews survive restarts, because they exist only in PostgreSQL.
- A policy decision depends only on its input and its bundle, so a decision can be replayed and its revision proven.
- One image, one Compose file and one lock file are the whole install, and the demo needs only Docker.

### Trade-offs

- **OPA is a separate process that can be down.** Mitigation: the gateway treats any failed or undefined answer as blocked (guarantee 1), waits for `/health?bundles=true` at start, and the release gate tests OPA unavailability.
- **Concurrent first requests for one operation each run the checker** before the lock decides which commits. Mitigation: the runner runs one check per checkout at a time, no database connection is held meanwhile, and once a preview commits, later retries are answered from the database without a check. Revisit if a real checker takes longer than a reviewer would wait.
- **Five services in Compose** where ContextForge runs one. Mitigation: one image, one Compose file, and the separation is what makes guarantee 4 and the checker boundary structural.
- **The checker runner is not a sandbox.** A check built to escape its container could. Mitigation: it holds nothing worth stealing and reaches nothing but the gateway; per-check containers are a horizon; the documentation says so.
- **The MCP specification and SDK are moving.** The next revision is due 2027-03-30 ([release cycle](https://blog.modelcontextprotocol.io/posts/mcp-release-cycle/)), mid-roadmap. Mitigation: the SDK's minor version is pinned, and MCP types stay in one module.
- **Configured bearer tokens do not expire or rotate.** Mitigation: they are stored hashed, loopback only, disposable; OAuth tokens are a horizon. A token is the only identity, so the documentation says so.
- **One person may operate both the agent and the reviewer account.** Then the review is a confirmation, not a two-person control, and the documentation says so.
- **Regal is in beta.** Mitigation: its version is pinned with the other tools.
- **The shared messages are not yet in a tag.** `checker_response/v1` and `preview_request/v1` were recorded on `parcel-desk`'s main branch by its pull request #37, which closed issue #9 on 15 December 2026, and Twinseed's two are being recorded. Mitigation: readers are built against a pinned tag and its cases file, and no schema is frozen before Twinseed's six cases pass.
- **Research gaps.** Styra's decision-replay page did not resolve, so no claim about commercial replay rests on it. What `opa check --strict` enforces beyond "compiler strict mode" was not confirmed. The prior-art search was by keyword, so a gateway that combines OPA and approval without saying so could have been missed; the documents therefore claim only the combination, for MCP, with the peers named.

## Review notes

A fresh agent ran the challenge pass on the first draft, with the ADR, `docs/PRODUCT.md`, the research notes and the brief, and the spec's seven questions plus five of the product's own (each guarantee's enforcing component, reviewer and agent security, overreach into the shared messages, the prior-art claim, and the product specification's testability). It changed the decision in these ways:

- **The checker moved out of the gateway** into its own runner service. The draft ran the bundled checker, which imports the agent's code, inside the gateway with its credentials and network.
- **PostgreSQL and OPA are no longer published on loopback.** The draft bound every port to 127.0.0.1, which let any local process, the agent included, reach the database and insert an approval with the demo's credentials.
- **The dispatch was reordered.** The draft ran the checker under the operation's row lock and before checking for a completed preview, so ten concurrent retries ran ten checks while holding pooled connections, and a retry after the workspace changed would report stale instead of returning the existing preview. Completed and rejected operations are now answered first, and the checker runs before the transaction.
- **An operation entity was added,** with terminal states and one open review at a time. The draft locked "the operation's row" with no such row, so two first calls could each open a review, and a rejection was final in name only.
- **A policy revision change voids the approval** and returns the operation to review, instead of being recorded as an operational error forever after.
- **An unrecognised verdict denies,** as the build guide's contract table says; only a missing or unreadable answer blocks. The draft said it blocked.
- **PostgreSQL became the only record.** The draft wrote the decision log beside the transaction, so a crash could separate the two.
- **Reviewer sign-in was specified** (hashed password, `SameSite=Strict` cookie, CSRF token, `Host` and `Origin` checks, a no-script Content Security Policy), agent tokens are stored hashed, and the two services got separate database roles. The draft's "a principal can never review its own request" compared two kinds of identity and was untestable.
- **Smaller changes:** one database clock for decision time and expiry; the approval's consumed flag dropped in favour of the preview's unique reference; a capabilities file to enforce deterministic Rego; the policy revision defined as the policy directory's git tree hash; `--watch` for replacing the policy during a review; a versioned policy input; times and durations in the log allowlist; a multi-architecture image and a containerised demo client; the prior-art claim limited to MCP gateways among those opened; the pyright alternative's reason corrected.

The pass also confirmed that the decision ties the product to no single vendor, and that it leaves week estimates to the roadmap. It suggested validating the checker's answer with the pinned JSON Schema instead of a hand-written reader. Not adopted: the schema rejects an unrecognised verdict as invalid, which would block where the contract requires a denial. The reader is instead tested against the pinned tag's examples and cases file.
