# ADR-0001: An async Python gateway and review service, an OPA server, and PostgreSQL

- **Status:** Proposed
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
- Approval is consumed and the preview inserted in one PostgreSQL transaction. A missing, malformed or unavailable policy or checker response blocks the action and leaves the approval unconsumed.
- The gateway and the bundled preview writer publish a read-only preview listing, which is not an agent tool.
- Identity comes from authentication at the host and from reviewed configuration, never from agent-supplied arguments. There is no identity provider.
- Briarhedge pins a tag of `parcel-desk` and uses its application. The checker response and the preview request with its answers are decided by Briarhedge and recorded there; their fields are not settled here.
- No schema is frozen until Twinseed's six cases pass against the real adapters. Briarhedge is released first in the trio.
- Zero-cost local operation: Docker Compose, loopback, a scripted MCP client, disposable data and credentials. MIT license.

**Open, settled here:** the libraries behind the stack (database access, migrations, testing, templating); how the policy bundle is packaged, versioned and tested; the Python, MCP and PostgreSQL versions and the MCP transport; and how "authenticated sessions" applies to the current MCP specification. Week estimates are settled in the roadmap.

### Peers reviewed

Each peer decides an agent's or a pipeline's action by policy, holds it for a person, or binds an approval to an exact artefact and checks it again before it runs.

| Peer | Link | Stack | What it tells us |
| :--- | :--- | :--- | :--- |
| Atlantis | [runatlantis.io docs](https://www.runatlantis.io/docs/policy-checking.html) | Go; BoltDB or Redis; one replica | Rego policy (Conftest) plus human approval before apply. Its approvals were not tied to the plan they approved ([command requirements](https://www.runatlantis.io/docs/command-requirements.html), [GHSA-5vwh-xc92-8h64](https://github.com/runatlantis/atlantis/security/advisories/GHSA-5vwh-xc92-8h64)); the fixes hash the plan file ([v0.49.0](https://github.com/runatlantis/atlantis/releases/tag/v0.49.0)) and recheck head and hash under the apply lock before the effect and before the database write ([PR #6605](https://github.com/runatlantis/atlantis/pull/6605)). |
| IBM ContextForge | [mcp-context-forge](https://github.com/IBM/mcp-context-forge) | Python, FastAPI, SQLAlchemy 2, Alembic, psycopg 3, PostgreSQL, Redis, MCP SDK 2 | The production Python MCP gateway runs the brief's libraries. OPA is a plugin; no human approval yet, and users ask for digest-bound, single-use approval ([#5437](https://github.com/IBM/mcp-context-forge/issues/5437)). In-memory worker state broke under several workers ([#5740](https://github.com/IBM/mcp-context-forge/issues/5740)); a renamed Alembic revision broke existing databases ([#5186](https://github.com/IBM/mcp-context-forge/issues/5186)). |
| agentgateway | [agentgateway](https://github.com/agentgateway/agentgateway) | Rust; CEL rules; JWT; Envoy ext_authz to OPA | Authorization rules cannot see tool arguments ([MCP authorization](https://agentgateway.dev/docs/standalone/latest/documentation/configuration/security/authorization/mcp-authz/)). A session opened on a deny-all route was reused on a permissive one ([GHSA-mvgg-jvj2-4frq](https://github.com/agentgateway/agentgateway/security/advisories/GHSA-mvgg-jvj2-4frq)), and a malformed request skipped authorization ([GHSA-qm3r-hhvc-62cp](https://github.com/agentgateway/agentgateway/security/advisories/GHSA-qm3r-hhvc-62cp)). |
| Docker MCP Gateway | [Docker MCP access controls](https://docs.docker.com/ai/sandboxes/governance/access-controls/mcp/) | Go gateway; Cedar in Docker Desktop (closed) | Each approval-gated call needs a new confirmation, bound by digest to the evaluated request and re-evaluated. The confirmation goes to the same client, so it "doesn't create administrator approval or separation of duties". |
| Microsoft Agent Framework | [Tool approval](https://learn.microsoft.com/en-us/agent-framework/agents/tools/tool-approval) | C#, Python, Go library | A response authorises a call only if it matches a recorded pending request; changed arguments need a new request or fail closed. Unlisted MCP tools default to no approval ([local MCP tools](https://learn.microsoft.com/en-us/agent-framework/agents/tools/local-mcp-tools)). |

Two questions earlier research left open were settled from primary sources:

- **Prior art.** Open-source MCP gateways already pair OPA with held approvals: [arbitus](https://github.com/harbefas/arbitus) (Rust, embedded Rego, approvals held in memory with the raw arguments and no digest, nothing re-evaluated after approval) and [agentic-governance-gateway](https://github.com/TH07008/agentic-governance-gateway) (TypeScript, OPA as WASM, a non-canonical hash compared at execution, approval not consumed). Replay from OPA decision logs exists as [policy content](https://github.com/Ravi041/mcp-policy-library). None combines gateway-fetched evidence, a separate reviewer, binding to the digests of a stored copy and the policy revision, a fresh check at dispatch, and consumption in the effect's transaction. The documents claim that combination, not any one part.
- **Sessions.** MCP 2026-07-28 is the current revision ([versioning](https://modelcontextprotocol.io/specification/versioning)) and removed "protocol-level sessions and the Mcp-Session-Id header" ([changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)). Over HTTP, authorization "MUST be included in every HTTP request" ([authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)), and cross-call state is keyed to the user derived from the verified token ([security best practices](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices)).

### Problems found in the brief's proposal

1. **"Map authenticated sessions to principals" has no protocol session to map.** The current revision removed them. ContextForge's dead-worker failure ([#5485](https://github.com/IBM/mcp-context-forge/issues/5485)) and agentgateway's session reuse across routes show what session-held state costs a gateway. The principal must come from the credential on each request, and pending reviews must be keyed to that principal, not to a connection.
2. **The libraries leave the transaction's shape open.** "SQLAlchemy" can mean an ORM unit of work that issues writes when it flushes. Guarantees 1 to 3 need one explicit transaction that locks the operation, rechecks, consumes and inserts, in that order, which Atlantis's fix shows is where the recheck belongs.
3. **"OPA sidecar" does not say how the policy revision is known.** A decision must record the revision OPA actually evaluated. OPA reports it per query with `provenance=true` from the bundle's `.manifest` ([REST API](https://www.openpolicyagent.org/docs/rest-api), [bundles](https://www.openpolicyagent.org/docs/management-bundles)), so policies must ship as a built bundle with a revision, not as loose files.
4. **OPA leaves failure handling to the caller.** Fail-closed "is entirely the responsibility of the software asking OPA", and an undefined decision returns 200 with no result ([operations](https://www.openpolicyagent.org/docs/operations), [integration](https://www.openpolicyagent.org/docs/integration)). A gateway that treated a 200 as a decision would fail open; agentgateway's deny rule that cannot be evaluated "denies nothing".
5. **Replay has no built-in tool.** Open-source OPA has no comparison of two policy versions; `opa eval` with a bundle and JSON output is the building block ([CLI](https://www.openpolicyagent.org/docs/cli)).

No problem was found with FastAPI, Pydantic and server-rendered HTML, with PostgreSQL, Alembic or Playwright, or with Docker Compose. The peers support each.

## Decision

The stack by component. The guarantees cited are those in `docs/PRODUCT.md`.

**Runtime**

- **Python 3.12 or later, tested on 3.12 and 3.15.** The SDK, FastAPI and SQLAlchemy 2.1 need 3.11, but 3.11 loses security fixes in October 2027, near the trio's `v1.0.0`; 3.12 is supported until October 2028 ([Python versions](https://devguide.python.org/versions/)), as ContextForge and `parcel-desk` require.
- **One concurrency model, asyncio,** in every process. The MCP SDK and FastAPI are ASGI frameworks, and the database layer below is async, so no blocking call runs beside the event loop.
- **uv with a committed lock file,** installed with `--locked` ([uv sync](https://docs.astral.sh/uv/concepts/projects/sync/)).

**Agent interface**

- **The official MCP SDK, `mcp` 2.x, serving revision 2026-07-28 over Streamable HTTP on 127.0.0.1.** v2 is the line that supports the current revision ([What's new](https://py.sdk.modelcontextprotocol.io/whats-new/)). The SDK's DNS-rebinding protection validates `Origin` and limits hosts to localhost by default ([ASGI](https://py.sdk.modelcontextprotocol.io/run/asgi/)), as the transport requires ([Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)).
- **Each request carries a bearer token from reviewed configuration,** verified by the SDK's `TokenVerifier` and mapped to one principal ([SDK authorization](https://py.sdk.modelcontextprotocol.io/run/authorization/)). Tools read the principal from the verified token, never from arguments or `clientInfo` (guarantee 4). Every pending review and operation is bound to that principal and refused to any other, as the specification's handle guidance requires.
- **A pending review is an ordinary tool result,** and the caller repeats the call under the same operation ID, as the owner fixed. TrueFoundry's gateway uses the same pending-then-retry pattern ([MCP tool approval](https://www.truefoundry.com/docs/ai-gateway/mcp/mcp-tool-approval)). The answer's shape is the preview request's answers in `parcel-desk`.
- **The MCP layer is one module.** The SDK's 2.0 migration cost ContextForge an estimated 11–16 weeks ([#5559](https://github.com/IBM/mcp-context-forge/issues/5559)); keeping SDK types out of the domain code bounds that cost when the 2027-03-30 revision arrives.

**Review service**

- **FastAPI with Jinja2 templates** ([templates](https://fastapi.tiangolo.com/advanced/templates/)), server-rendered HTML forms, no JavaScript build.
- **A separate process on its own loopback port, with its own reviewer credential.** The agent's tools and the reviewer's routes share no listener and no credential, so "separate the reviewer route from agent tools" holds by construction (guarantee 4). It also serves the read-only preview listing from committed rows.

**Decisions**

- **An OPA 1.x server (`opa run --server`) beside the gateway, loading one built bundle.** It is OPA's recommended deployment ([integration](https://www.openpolicyagent.org/docs/integration)) and the brief's "OPA sidecar".
- **The bundle holds the Rego rules (Rego v1) and the reviewed membership and capability data,** built with `opa build --revision`. The policy revision therefore covers both rules and data, and replay is reproducible from the bundle file alone.
- **The gateway queries `POST /v1/data/<path>` with `provenance=true` and records the reported bundle revision as the decision's policy revision.** A non-200 response, a missing result, a result outside allow, deny and review, or a revision other than the approval's blocks the action (guarantee 1). Readiness is `GET /health?bundles=true`.
- **Policies take everything from `input` and bundle data.** The gateway supplies the principal, action record, evidence verdict and digests, approval state, and the decision time from its server clock. Rego never calls `http.send` or reads the clock, so a decision depends only on its recorded input and bundle (guarantee 5).
- **OPA's own decision logging stays off.** Its log carries the full input ([decision logs](https://www.openpolicyagent.org/docs/management-decision-logs)), which guarantee 6 forbids. Briarhedge writes its own log.

**State**

- **PostgreSQL 18,** supported until November 2030 ([versioning](https://www.postgresql.org/support/versioning/)), pinned by image digest in Compose.
- **SQLAlchemy 2.1 Core with an async engine on psycopg 3,** SQLAlchemy 2.1's default PostgreSQL driver ([PostgreSQL dialect](https://docs.sqlalchemy.org/en/21/dialects/postgresql.html)). Core rather than the ORM, so every write is an explicit statement in an explicit transaction.
- **The dispatch transaction:** at Read Committed, lock the operation's row with `SELECT ... FOR UPDATE`, ask the checker and OPA, verify the approval is unconsumed, unexpired and bound to identical facts, mark it consumed, insert the preview and the audit event, commit. Concurrent retries wait on the lock and then find the committed preview ([transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html)). Unique constraints on the preview's operation ID and approval reference back this up (guarantees 1–3).
- **Alembic migrations.** Revision identifiers never change once merged (ContextForge #5186). CI applies every migration to an empty database, round-trips the newest one, and runs `alembic check` ([autogenerate](https://alembic.sqlalchemy.org/en/latest/autogenerate.html)).
- **No other store.** Pending reviews, approvals and operations live only in PostgreSQL, never in process memory; no Redis, queue or scheduler. Expiry is computed from stored timestamps when a call or a reviewer reads a request, so nothing needs to sweep.

**Evidence**

- **The checker is a command from reviewed configuration:** an argument list run without a shell, in the configured checkout, with a timeout and bounded output. A timeout or crash blocks the action.
- **Its answer is read into Pydantic models of the checker response at the pinned `parcel-desk` tag.** Unknown fields are ignored and an unrecognised verdict blocks, as the build guide requires. The models are tested against the tag's examples and cases file. The bundled checker runs the nickname fixture's receipt check from outside the checkout and reads its JUnit XML (pytest `xunit2`, as `parcel-desk` settled).

**Logs, corpus and replay**

- **Decision log:** JSON Lines written by the gateway from a model whose fields are an allowlist of identifiers, outcome codes and digests (guarantee 6).
- **Policy corpus:** complete synthetic policy inputs in their own JSON Lines file, written only when corpus recording is switched on, never derived from the decision log.
- **Replay:** a command that evaluates each corpus input against two bundle files with `opa eval -b` ([CLI](https://www.openpolicyagent.org/docs/cli)) and writes a report separating newly permitted actions, new restrictions and changed reason text. It opens no database connection (guarantee 5). CI runs it on every policy change against the bundle on `main`, keeps the report as an artifact, and flags newly permitted actions for review.

**Testing**

- **pytest** in strict mode with warnings as errors ([reference](https://docs.pytest.org/en/stable/reference/reference.html)), with async tests through AnyIO's pytest plugin, which the SDK and Starlette already depend on.
- **Real PostgreSQL and a real OPA server in tests,** started by the same Docker Compose file as the demo, because the guarantees are about concurrent transactions and live policy answers.
- **Playwright** through pytest-playwright for the reviewer's flow ([test runners](https://playwright.dev/python/docs/test-runners)), as ContextForge does for its pages.
- **Rego:** table-driven `opa test` cases with `--fail-on-empty` and a coverage threshold, `opa check --strict`, `opa fmt --fail`, and the Regal linter ([policy testing](https://www.openpolicyagent.org/docs/policy-testing), [Regal](https://github.com/open-policy-agent/regal)). The release gate's expectation table of at least 100 combinations is a data file kept apart from the policy, and runs through both `opa test` and the gateway end to end.
- **Static checks:** ruff for formatting and lint, mypy in strict mode.

**Packaging and delivery**

- **One Python package with one entry point per role:** gateway, review service, replay, export and the bundled checker. One container image runs both services, published to the GitHub Container Registry and referenced by digest in the Compose files.
- **Docker Compose** runs OPA, PostgreSQL, the gateway and the review service, with every port bound to 127.0.0.1.
- **`parcel-desk` is pinned by tag and commit.** A clone outside the agent's checkout runs the shared schema test and the fixture's check, and the agent's checkout is `git archive <tag>:app`, as `parcel-desk` settled.

**What this decision rules out**

- An ORM unit of work, or any write outside an explicit transaction.
- Redis, a message queue, a background worker or a scheduler.
- Process memory or protocol sessions as the home of any pending review, approval or operation.
- The stdio transport, which cannot carry a per-request credential.
- An embedded Rego engine (OPA as WASM, `regorus`) in place of the OPA server.
- `http.send`, `time.now_ns` or any other non-deterministic input inside Rego.
- Caching an answer from the checker or OPA.
- A tool parameter that carries a digest, verdict, diff, path or identity.
- A JavaScript build or single-page application for the review page.
- OPA's own decision logging, and any log field outside the allowlist.

## Alternatives considered

- **The brief's proposal as written.** Kept: the official MCP SDK, FastAPI with Pydantic and server-rendered HTML, an OPA sidecar with table-driven Rego tests, PostgreSQL with SQLAlchemy and Alembic, pytest, Playwright and Docker Compose. ContextForge runs the same libraries in production, and OPA's REST, bundle and provenance features supply the policy revision. Changed: per-request bearer tokens replace session mapping, because the current specification has no sessions; SQLAlchemy is used through Core in one explicit dispatch transaction; replay is built on `opa eval`, because OPA has no comparison tool.
- **Cedar** (Docker, AWS AgentCore). Most documented MCP gateways with approval use it. Not weighed further: the owner fixed OPA and Rego as the showcased decision engine.
- **An embedded Rego engine** (arbitus's `regorus`, agentic-governance-gateway's OPA WASM). Not chosen: it is not OPA's own evaluator, reports no bundle revision with each decision, and would replace the sidecar the owner chose.
- **Pending review through the MCP tasks extension, or an `input_required` result.** Not chosen: the Python SDK has not implemented the tasks extension ([What's new](https://py.sdk.modelcontextprotocol.io/whats-new/)), and `input_required` hands the client a state the server must treat as attacker-controlled ([MRTR](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/mrtr)). The owner's repeat-call design needs neither. Tasks are a horizon.
- **Approval by elicitation to the agent's own client** (Docker; ContextForge's direction in [#5574](https://github.com/IBM/mcp-context-forge/issues/5574)). Not chosen: the requester's client would be the approval surface, which is not a separate reviewer.
- **Mounting the MCP endpoint inside the FastAPI application,** as the SDK documents and ContextForge does. Not chosen: agent and reviewer would share a listener, and their separation would depend on routing code rather than on two processes with two credentials.
- **Serializable transactions with retry** instead of a row lock. Not chosen: a retried transaction would run the checker again for each serialization failure; a lock on the operation row makes concurrent retries wait once.
- **psycopg 3 with plain SQL migrations,** as `parcel-desk` does with SQLite. Not chosen: Alembic gives a drift check against the table definitions and tested downgrades, which a PostgreSQL schema that changes across six phases needs.
- **testcontainers for test databases.** Not chosen: its PostgreSQL module defaults to psycopg2 and `postgres:latest` ([docs](https://testcontainers-python.readthedocs.io/en/latest/community/postgres.html)), and Compose already defines the services.
- **pyright in strict mode,** as the MCP SDK uses. Not chosen: it needs Node.js in CI, and mypy strict is already the portfolio's checker in `parcel-desk`.
- **A synchronous database layer.** Not chosen: it would put blocking calls inside two async frameworks.

## Consequences

The decision buys guarantees that hold under concurrency and restarts, at the cost of four processes where a demo could run one.

### Positive

- Every guarantee in `docs/PRODUCT.md` has an enforcing component: OPA's answer and the fail-closed client for guarantee 1; the action record, the dispatch transaction and the unique constraints for guarantees 2 and 3; the token verifier, the parameterless evidence and the separate review service for guarantee 4; the database-free replay command for guarantee 5; the allowlisted log model for guarantee 6.
- Pending reviews survive restarts, because they exist only in PostgreSQL.
- A policy decision depends only on its input and its bundle, so a decision can be replayed and its revision proven.
- One image, one Compose file and one lock file are the whole install.

### Trade-offs

- **OPA is a separate process that can be down.** Mitigation: the gateway treats any failed or undefined answer as blocked (guarantee 1), waits for `/health?bundles=true` at start, and the release gate tests OPA unavailability.
- **The checker runs while the operation's row is locked,** so concurrent retries of one operation wait for one checker run. Mitigation: the checker has a timeout, and the lock covers one operation, never the table. Revisit if a real checker takes longer than a reviewer would wait.
- **Four processes in Compose** where ContextForge runs one. Mitigation: one image and one Compose file; the separation is what makes guarantee 4 structural.
- **The MCP specification and SDK are moving.** The next revision is due 2027-03-30 ([release cycle](https://blog.modelcontextprotocol.io/posts/mcp-release-cycle/)). Mitigation: the SDK's minor version is pinned, and MCP types stay in one module.
- **Configured bearer tokens do not expire or rotate.** Mitigation: loopback only, disposable demo credentials, and OAuth tokens as a horizon. A token is the only identity, so the documentation says so.
- **One person may operate both the agent and the reviewer account.** Then the review is a confirmation, not a two-person control, and the documentation says so.
- **Regal is in beta.** Mitigation: its version is pinned with the other tools.
- **The two shared messages are still being decided** in `parcel-desk` issue #9. Mitigation: readers are built against the pinned tag and its cases file, and no schema is frozen before Twinseed's six cases pass.
- **Research gaps.** Styra's decision-replay page did not resolve, so no claim about commercial replay rests on it. What `opa check --strict` enforces beyond "compiler strict mode" was not confirmed. The prior-art search was by keyword, so a gateway that combines OPA and approval without saying so could have been missed; the documents therefore claim only the combination, with the peers named.

## Review notes

The challenge pass has not run yet. It runs before Gate 1, and this section then records what it changed.
