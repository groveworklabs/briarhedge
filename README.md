# Briarhedge

Policy and human approval for a coding agent's MCP tool calls.

> **Status:** pre-release. The first phase, `v0.1.0`, is under way: the repository, its services and CI are scaffolded, and none of the capabilities below is available yet.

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

## Capabilities (`v1.0.0` scope)

Planned for `v1.0.0`; none is available yet.

- **Three MCP tools** on a pinned copy of the shared Parcel Desk application: `read_receipt`, `check_patch` and `publish_preview`, each authenticated and decided by policy.
- **Evidence the gateway fetches itself** from a configured checker; the agent will name a project and an operation, never a digest, verdict, diff or path.
- **A review page** where a separate reviewer will see the exact diff, its digests, the test summary and the expiry, and approve or reject.
- **Approvals bound to one exact action,** consumed in the same transaction that writes the preview, so a changed patch, a new policy or an expired approval will write nothing.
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
