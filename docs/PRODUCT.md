# Briarhedge — Product Specification

Briarhedge is a policy and human-approval gateway for a coding agent's MCP tool calls. A policy maintainer writes the rules in Rego, a separate reviewer approves one exact proposed change, and the gateway writes a receipt preview only if that same change still passes its checks when it runs.

It is a portfolio demonstration, run locally on synthetic data, of which guarantees come from policy evaluation and which need transactional application logic. It is one of the Grovework Labs flagship trio, with Latticevine, whose workflow calls the gateway, and Twinseed, which grades the gateway's behaviour.

## Problem

From the owner's brief: a reviewer approves a receipt preview for one patch. The agent revises the patch, resumes an old workflow and presents the earlier approval. A broad "approved for this session" flag leaves the reviewer guessing which version will run. A useful gateway must bind the decision to the exact proposed action, check it again at execution and preserve evidence if a response is lost.

The same failures appear in the projects the research reviewed. These pains are drawn from that research, for the owner to confirm at Gate 1:

- **An approval outlives the change it approved.** Atlantis "does not check whether the approval was given before or after the latest plan or push". [Atlantis command requirements](https://www.runatlantis.io/docs/command-requirements.html)
- **What runs is not what was reviewed.** Atlantis applied whatever plan files were on disk, including stale and mixed-commit plans. [atlantis#6529](https://github.com/runatlantis/atlantis/issues/6529) A comment on one pull request could replace another's reviewed plan. [GHSA-5vwh-xc92-8h64](https://github.com/runatlantis/atlantis/security/advisories/GHSA-5vwh-xc92-8h64)
- **A production MCP gateway still cannot hold a tool call for a person.** ContextForge's users ask for approvals bound to a digest of the exact call and usable once, and point out that a tool-level flag ignores changed parameters. [mcp-context-forge#5437](https://github.com/IBM/mcp-context-forge/issues/5437) Where gateways do hold calls, the approval is tied to the tool and requester rather than the arguments, [TrueFoundry](https://www.truefoundry.com/docs/ai-gateway/mcp/mcp-tool-approval) or kept in memory with no digest. [arbitus](https://github.com/harbefas/arbitus)
- **Policy cannot see what the call will do.** agentgateway's MCP authorization rules run without the tool's arguments. [agentgateway MCP authorization](https://agentgateway.dev/docs/standalone/latest/documentation/configuration/security/authorization/mcp-authz/)
- **A resumed run repeats the action.** Restoring an older run snapshot in the OpenAI Agents SDK can run a tool again; there is no exactly-once guarantee. [OpenAI Agents SDK, human in the loop](https://openai.github.io/openai-agents-python/human_in_the_loop/)
- **The approver is the requester.** Docker's MCP gateway confirms in the same client and says it "doesn't create administrator approval or separation of duties". [Docker MCP access controls](https://docs.docker.com/ai/sandboxes/governance/access-controls/mcp/)

## Users

Each user needs one or two things from Briarhedge.

- **Agent developers** connect an agent to the gateway. They need a declared set of tools scoped to one project and environment, and an answer they can act on: allow, deny, or a pending review with its ID and expiry, so that a workflow can pause and repeat the call later.
- **Release reviewers** decide on a consequential change. They need to see the exact diff, its patch digest, the test report and the expiry before deciding, and to know that their decision covers that diff and nothing else.
- **Policy maintainers** change the Rego rules. They need to see, before adopting a revision, which past decisions it would change, classified as more permissive, more restrictive or reworded.
- **Auditors** reconstruct what happened. They need to follow one operation from the requesting identity through the policy revision, reviewer and evidence digest to the preview it produced, without the log holding patch text or receipt contents.
- **The trio's maintainers** integrate with the gateway. Latticevine needs a gateway that asks its verifier's status command for evidence and answers a repeated call under the same operation ID. Twinseed needs a preview listing read from committed state and a governance case for each operation, keyed by operation ID.

## Product model and scope

Briarhedge is open source under the MIT license, released as git tags of this repository with a container image published by digest. There is no hosted service and no edition. It runs on one machine through Docker Compose, bound to loopback, at no cost.

`v1.0.0` includes:

- **The MCP endpoint** with three tools on a pinned copy of the shared Parcel Desk application: `read_receipt`, `check_patch` and `publish_preview`. Every call is authenticated and decided by policy, following the brief's decision table.
- **The checker interface.** Reviewed configuration maps each project and environment to one checkout and one checker command. A bundled checker runs the nickname fixture's receipt check and answers pass or fail; a scripted checker supplies the other verdicts in tests; Latticevine's verifier status command can replace either. Every checker runs outside the gateway, because the checks run code the agent wrote.
- **The review page,** where a separate reviewer signs in, sees the stored diff, its digests, the test summary and the expiry, and approves or rejects.
- **The preview writer,** which consumes an approval and writes the preview in one transaction, and the **read-only preview listing**, which is not an agent tool.
- **The decision log,** JSON Lines of identifiers, outcome codes, digests and times, written from committed state.
- **Policy replay and its report:** a fixed corpus of synthetic policy inputs evaluated against two pinned policy bundles, offline and in CI, with newly permitted actions flagged.
- **The governance case export** for Twinseed, and the configuration that points the checker at Latticevine's verifier.
- **The release:** source, multi-architecture container image digests, Compose files, sample policies, the test matrix and a scrubbed audit walkthrough, from which a clean install reproduces the four-part demo through a scripted MCP client.

Five messages cross the trio's boundaries, and all live in `groveworklabs/parcel-desk`, which this repository pins by tag. Briarhedge decides two, `checker_response/v1` and `preview_request/v1` with its answers. Twinseed decides the two Briarhedge publishes, `preview_listing/v1` and `governance_case/v1`. Their fields are settled there, not here.

The road to `v1.0.0` follows the trio's build order. `v0.1.0` stands alone on the pinned shared application. Expiry, concurrency and reconciliation follow, then one real path through Latticevine's adapter, then policy replay. Briarhedge is frozen and released first in the trio, once Twinseed's six governance cases pass against the real adapters.

After `v1.0.0`, as minor releases, each waiting for a named need:

- the extensions' hooks into the trio, such as a checker answering `checker_response/v1` for another sample application;
- the MCP tasks extension for pending reviews, once the Python SDK implements it;
- signed policy bundles;
- OAuth tokens from an authorization server in place of configured bearer tokens;
- a checker runner that isolates each check in its own container.

## Guarantees

These six hold at every release. Each is enforced by a test, and the pull request template asks the reviewer to check them.

1. **No preview without a fresh pass and a fresh allow.** A preview is written only after, in the same call, the checker has answered pass with the patch and evidence digests the approval is bound to, and OPA has answered allow under the policy revision the approval is bound to. The gateway checks the pass and the digests itself as well as giving them to the policy. A missing, malformed or unavailable answer from the checker or OPA blocks the action, leaves the approval unconsumed and is recorded as an operational error, separately from denials. Any verdict other than pass denies, including one the gateway does not recognise.
2. **An approval authorises exactly one stored action, once.** It is bound to the canonical action record (principal, tool, normalised arguments, project, environment, operation ID, patch digest and evidence digest), the policy revision, the reviewer and an expiry counted from the request on the database's clock. A changed digest denies the call as stale. A new policy revision or a passed expiry voids the approval, and the next call opens a new review for the same operation while its digests are unchanged. The approval is consumed by the preview that references it, in the same transaction, and no second preview can reference it.
3. **One preview per operation, and a rejection is final.** Retrying a completed operation, after a lost response or as ten concurrent calls, returns the existing preview's ID when policy allows the caller to read that operation's receipt; it asks no checker and writes nothing. A rejected operation never produces a preview.
4. **The agent supplies no evidence and cannot approve.** The agent's identity comes from the credential on each request, mapped to a principal by reviewed configuration. Its tools take a project and an operation, never a digest, verdict, diff, path or identity. Agent credentials work only at the gateway and reviewer credentials only at the review service, and the gateway's database role cannot record an approval.
5. **Simulation changes nothing.** Policy replay reads a corpus and two policy bundles and writes only its report: the database, the decision log and the preview listing are the same before and after it.
6. **Logs hold identifiers, not content.** The decision log and the governance case export carry allowlisted identifiers, outcome codes, digests, times and durations only. Patch text, test output, checker messages, receipt contents and prompts never appear in them; the stored copy of a patch stays in the database.

## Architecture and data model

Five services run on one machine under Docker Compose. Only the gateway's MCP endpoint and the review service are reachable from the host, each on its own loopback port; the agent cannot reach the checker runner, OPA or the database.

```mermaid
flowchart LR
    Agent["MCP client<br>(agent, scripted client or Latticevine adapter)"] -- "bearer token, tool call" --> GW["Gateway<br>MCP endpoint"]
    GW -- "run the configured check" --> RUN["Checker runner<br>no secrets, no route to state"]
    RUN -- "reads, read-only" --> CO["Checkout<br>(export of parcel-desk app/ at a pinned tag)"]
    GW -- "input, provenance" --> OPA["OPA server<br>policy bundle"]
    GW -- "one transaction per dispatch" --> PG[("PostgreSQL")]
    Reviewer -- "sign-in, review" --> RV["Review service<br>FastAPI pages"]
    RV --> PG
    PG -- "committed rows" --> OUT["Decision log, preview listing,<br>governance case export"]
    OUT -. "read by" .-> TS["Twinseed"]
    Replay["Replay command"] -- "corpus + two bundles" --> REPORT["Comparison report"]
```

- **The gateway** owns the MCP endpoint, the canonical action record, the calls to the checker runner and OPA, and the preview writer. For each call it authenticates the request, builds the action record, asks for evidence where the tool needs it, and sends OPA the record, the evidence verdict and digests, the state of any approval, and the decision time. It never caches an answer from either.
- **The checker runner** runs the configured checker command on the configured checkout, never inside it, and returns its answer. It holds no credentials and has no route to OPA or the database, because the checks import and run the code the agent wrote. It also renders `read_receipt`'s synthetic receipt from the pinned application.
- **OPA** owns the decision: allow, deny or review, with a reason. The bundle holds the Rego rules and the reviewed membership and capability data, and its revision is the policy revision recorded with every decision.
- **The review service** owns the reviewer's sign-in and pages, and the read-only preview listing. Approving records consent and dispatches nothing: the caller repeats `publish_preview` under the same operation ID, and the gateway revalidates and dispatches. The gateway never calls the client and resumes no workflow.
- **PostgreSQL** is the only record. The decision log and the governance case export are written from committed rows, so they never show an action that rolled back or miss one that committed.
- **The replay command** owns policy simulation. It never connects to the database or the gateway.

### Entities

- **Operation:** one `publish_preview` operation, keyed by an operation ID unique across all runs, of lowercase letters, digits and hyphens and at most 64 characters, as a random UUID is; a project is named the same way. It holds its principal, project and environment, the patch and evidence digests of its first request, and its state: open, completed or rejected.
- **Action record:** the canonical record of one call, immutable once written: principal, tool, normalised arguments, project, environment, operation ID, patch digest and evidence digest.
- **Stored copy:** the patch and bounded test summary the checker returned, beside its action record. The patch digest is recomputed over this copy, the reviewer sees it, and the preview is rendered from it.
- **Decision:** one evaluation of one action record: its ID, outcome, reason, policy revision and time. Operational errors are their own outcome, never denials.
- **Review request:** a pending review of one action record, with its review ID, the policy revision and its expiry. An operation has at most one open review; repeating the call while it is open returns the same review.
- **Approval:** a reviewer's decision on one review request: the reviewer, approve or reject, and the time. A rejection completes its operation as rejected.
- **Preview:** the effect, written once per operation. It references the approval it consumed and carries the operation ID, preview ID and patch digest that the listing publishes.

### Constraints that enforce the guarantees

- Operation IDs are unique. A preview's operation ID and its approval reference are each unique, so a second preview for an operation, or a second use of an approval, cannot commit (guarantees 2 and 3). A partial unique index allows one open review per operation.
- A completed or rejected operation is answered from the database before any checker runs (guarantee 3).
- A dispatch runs the checker first, holding no database connection. Then, in one transaction, it records the operation if new, locks it, returns the committed preview if one now exists, reads the decision time from the database clock, requires a pass with identical digests, asks OPA, and inserts the preview that consumes the approval. Concurrent retries wait on the lock and then find the committed preview (guarantees 1, 2 and 3).
- The gateway and the review service connect as different database roles. Only the review service's role can record an approval, and neither role can update or delete action records, stored copies, decisions, approvals or previews (guarantee 4).

## Non-goals for v1.0.0

- An identity provider, an OAuth authorization server, or user management beyond two configured agent identities and one reviewer account.
- A universal MCP proxy. Briarhedge serves its own three tools and forwards nothing to other servers.
- A production compliance service, multi-tenant teams or role hierarchies.
- Governing actions outside the gateway. Only the gateway can invoke the bundled preview writer.
- Publishing to production, handling customer data, or exactly-once execution for arbitrary downstream tools.
- A sandbox against a hostile agent. The checker runner keeps the gateway's credentials and state out of the checks' reach; it does not contain code built to escape a container.
- A two-person control when one person operates both the agent and the reviewer account. The documentation calls that a confirmation.
- An agent loop or any model call. Latticevine owns the trio's agent loop, and the demo uses a scripted MCP client.
- Defining, renaming or settling the fields of the shared messages. `parcel-desk` records them, and the project that decides each one proposes every change.
- A hosted service, or network access beyond loopback.
