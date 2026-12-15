Follow `AGENTS.md` at the repository root. It is the canonical guide for every coding agent in this repository.

## Quick reference

- Product specification: `docs/PRODUCT.md`; roadmap: `docs/ROADMAP.md`; stack decision: `docs/adr/0001-async-python-gateway-opa-server-postgresql.md`.
- Async Python 3.12+ gateway (MCP SDK) and review service (FastAPI), a checker runner, an OPA server and PostgreSQL. Only the checker runner runs the agent's code; PostgreSQL is the only record; no Redis, queue, scheduler, ORM unit of work, embedded Rego or stdio transport.
- Invariants, in full in `AGENTS.md`: 1. OPA fails closed; 2. the gateway checks the evidence itself; 3. an approval binds the whole record; 4. dispatch is one transaction in a fixed order; 5. retries never write twice; 6. identity only from the verified credential; 7. agents and reviewers never share a door; 8. agent code runs only in the checker runner; 9. policy is deterministic; 10. replay is read-only; 11. logs and exports from committed rows through allowlists; 12. credentials stored only as hashes.
- The shared messages live in `groveworklabs/parcel-desk`; never define their fields here.
- Branches: `<type>/<issue-number>-<short-kebab-summary>`. Pull request titles: Conventional Commits, with an area as the scope.
- Each pull request addresses one sub-issue: `Closes #<number>` from the one that completes it, `Refs #<number>` from an earlier one.
- Verification: `make lint`, `make test`, `make policy-test`, `make build` and `make audit`, with uv and Docker; `AGENTS.md` section 3 says what each runs.
