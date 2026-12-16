# Briarhedge

Policy and human approval for a coding agent's MCP tool calls.

> **Status:** pre-release. Phase `v0.2.0` runs as a standalone demo on your machine (see [Run the demo](#run-the-demo)), with review expiry, policy changes during a review, concurrent and lost-response retries, failure handling and restarts. Policy replay and the integration with Latticevine and Twinseed come in later phases.

## Why Briarhedge?

A reviewer approves a receipt preview for one patch. The agent revises the patch, resumes an old workflow and presents the earlier approval. A broad "approved for this session" flag leaves the reviewer guessing which version will run.

Briarhedge binds each approval to the exact proposed action, checks the evidence and the policy again when the action runs, and writes the effect at most once per operation, even when a response is lost. Its policy is Rego, evaluated by Open Policy Agent, and a policy maintainer can replay recorded requests against a proposed rule change before adopting it.

It is a local, zero-cost demonstration of which guarantees come from policy evaluation and which need transactional application logic. It is one of the [Grovework Labs](https://github.com/groveworklabs) flagship trio, with Latticevine, whose workflow calls the gateway, and Twinseed, which grades it.

## Architecture

```mermaid
flowchart LR
    Agent["MCP client"] -- "bearer token" --> GW["Gateway<br>MCP endpoint"]
    GW --> RUN["Checker runner"]
    RUN --> CO["Checkout of the<br>pinned Parcel Desk app"]
    GW --> OPA["OPA server"]
    GW --> PG[("PostgreSQL")]
    Reviewer --> RV["Review service"]
    RV --> PG
```

The agent reaches only the gateway, which asks the checker runner for evidence about the agent's checkout and asks OPA for a decision. A consequential action waits for a reviewer on the review service, a separate process with its own sign-in. When the agent repeats the call, the gateway checks everything again and writes the preview in one PostgreSQL transaction. The guarantees and data model are in the [product specification](docs/PRODUCT.md).

## Run the demo

The demo needs only Docker and `make`. A scripted MCP client plays both the agent and the reviewer, with no model:

```bash
make demo
```

`docker compose --profile demo up` runs the same demo and keeps the services running afterwards. Either way the demo:

1. reads the seeded receipt, applies patch A (the collection nickname "Sam"), checks it and requests its preview, which waits for review. The agent's token is refused at the review page, and the reviewer approves.
2. changes the checkout to patch B and repeats the request: it is denied as stale, and no preview is written.
3. requests patch B under a new operation ID; once approved, the answer to its first delivery is lost after the preview commits, and the call repeated under the same operation ID returns that preview. Exactly one preview is written, and the read-only preview listing shows it.
4. has a third request rejected: repeating it returns the rejection and writes nothing.

It checks every outcome, fails on any other, then prints the preview listing and the decision log, one JSON line per decision and reviewer action.

**One person in both roles makes a confirmation.** Here one script holds the agent's token and the reviewer's password, so a review confirms the request rather than being a second person's control. The guarantees still hold: the approval covers one exact patch, is checked again when the preview is written, and is used once.

**Every demo starts from an empty database, but the stack's data survives restarts.** PostgreSQL keeps it in a volume, so a pending review or an approval outlives a restart of any service, and `make demo` empties that volume first. `make restarts` restarts all five services under open reviews and checks that they survive, and that a review whose deadline passes meanwhile stays void.

**Credentials are disposable and never on your disk.** The stack generates its database passwords, an agent token and a reviewer password on its first start, keeps each in a Docker volume that only the services needing it mount, and stores only hashes in its configuration. `docker compose down --volumes` discards them. To try it yourself, start the stack with `docker compose up` and:

- review at <http://127.0.0.1:8401>, signing in as `reviewer` with the password `make reviewer-password` prints;
- connect an MCP client to <http://127.0.0.1:8400/mcp>, as `agent-a`, with the bearer token `make agent-token` prints.

Both services answer only on 127.0.0.1, and the gateway accepts only a loopback `Host`.

**A new policy takes effect while the stack runs.** OPA watches its bundle file, so copying a bundle over it, built from `policy/` with `opa build --revision` as the `Dockerfile`'s `bundle` stage builds it, makes the next decision report the new revision: `docker compose cp bundle.tar.gz opa:/bundle.tar.gz`. An approval given under the previous revision is then void, and the agent's next call opens a new review.

## Capabilities (`v1.0.0` scope)

Working in the `v0.2.0` demo, apart from policy replay and the governance case export:

- **Three MCP tools** on a pinned copy of the shared Parcel Desk application: `read_receipt`, `check_patch` and `publish_preview`, each authenticated and decided by policy.
- **Evidence the gateway fetches itself** from a configured checker; the agent names a project and an operation, never a digest, verdict, diff or path.
- **A review page** where a separate reviewer sees the exact diff, its digests, the test summary and the expiry, and approve or reject.
- **Approvals bound to one exact action,** consumed in the same transaction that writes the preview, so a changed patch, a new policy or an expired approval writes nothing.
- **One preview per operation,** however many times the agent retries.
- **Policy replay** of a corpus of synthetic requests against two policy bundles, with newly permitted actions flagged in CI.
- **A decision log, a preview listing and a governance case export** for auditors and for Twinseed, holding identifiers and digests, never content.

## Tech Stack

Python 3.12+ throughout, with asyncio:

- the official MCP SDK over Streamable HTTP for the agent's endpoint;
- FastAPI with Jinja2 for the review page;
- an Open Policy Agent server loading a Rego bundle;
- PostgreSQL 18 through SQLAlchemy Core and Alembic;
- Docker Compose to run it all on loopback.

The reasons, and the alternatives weighed, are in [ADR-0001](docs/adr/0001-async-python-gateway-opa-server-postgresql.md).

## Documentation

- [Product specification](docs/PRODUCT.md)
- [Roadmap to `v1.0.0`](docs/ROADMAP.md)
- [Stack decision](docs/adr/0001-async-python-gateway-opa-server-postgresql.md)
- [Agent guide](AGENTS.md)
- [Contributing](CONTRIBUTING.md) and [security policy](SECURITY.md)

## License

MIT. See [LICENSE](LICENSE).
