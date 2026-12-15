# Briarhedge — Product Specification

Briarhedge is a policy and human-approval gateway for a coding agent's MCP tool calls. A policy maintainer writes the rules in Rego, a separate reviewer approves one exact proposed change, and the gateway writes a receipt preview only when that same change still passes its checks at the moment of execution.

It is a portfolio demonstration, run locally on synthetic data, of which guarantees come from policy evaluation and which need transactional application logic. It is one of the Grovework Labs flagship trio, with Latticevine, whose workflow calls the gateway, and Twinseed, which grades the gateway's behaviour.

## Problem

From the owner's brief: a reviewer approves a receipt preview for one patch. The agent revises the patch, resumes an old workflow and presents the earlier approval. A broad "approved for this session" flag leaves the reviewer guessing which version will run. A useful gateway must bind the decision to the exact proposed action, check it again at execution and preserve evidence if a response is lost.

The same failures appear in the projects the research reviewed. These pains are drawn from that research, for the owner to confirm at Gate 1:

- **An approval outlives the change it approved.** Atlantis "does not check whether the approval was given before or after the latest plan or push". [Atlantis command requirements](https://www.runatlantis.io/docs/command-requirements.html)
- **What runs is not what was reviewed.** Atlantis applied whatever plan files were on disk, including stale and mixed-commit plans. [atlantis#6529](https://github.com/runatlantis/atlantis/issues/6529) A comment on one pull request could replace another's reviewed plan. [GHSA-5vwh-xc92-8h64](https://github.com/runatlantis/atlantis/security/advisories/GHSA-5vwh-xc92-8h64)
- **No way to hold one tool call for a person.** ContextForge users ask for approvals bound to a digest of the exact call and usable once, and point out that a tool-level flag ignores changed parameters. [mcp-context-forge#5437](https://github.com/IBM/mcp-context-forge/issues/5437)
- **Policy cannot see what the call will do.** agentgateway's MCP authorization rules run without the tool's arguments. [agentgateway MCP authorization](https://agentgateway.dev/docs/standalone/latest/documentation/configuration/security/authorization/mcp-authz/)
- **A resumed run repeats the action.** Restoring an older run snapshot in the OpenAI Agents SDK can run a tool again; there is no exactly-once guarantee. [OpenAI Agents SDK, human in the loop](https://openai.github.io/openai-agents-python/human_in_the_loop/)
- **The approver is the requester.** Docker's MCP gateway confirms in the same client and says it "doesn't create administrator approval or separation of duties". [Docker MCP access controls](https://docs.docker.com/ai/sandboxes/governance/access-controls/mcp/)

## Users

Each user needs one or two things from Briarhedge.

- **Agent developers** connect an agent to the gateway. They need a declared set of tools scoped to one project and environment, and an answer they can act on: allow, deny, or a pending review with its request ID and expiry, so that a workflow can pause and repeat the call later.
- **Release reviewers** decide on a consequential change. They need to see the exact diff, its patch digest, the test report and the expiry before deciding, and to know that their decision covers that diff and nothing else.
- **Policy maintainers** change the Rego rules. They need to see, before adopting a revision, which past decisions it would change, classified as more permissive, more restrictive or reworded.
- **Auditors** reconstruct what happened. They need to follow one operation from the requesting identity through the policy revision, reviewer and evidence digest to the preview it produced, without the log holding patch text or receipt contents.
- **The trio's maintainers** integrate with the gateway. Latticevine needs a gateway that asks its verifier's status command for evidence and answers a repeated call under the same operation ID. Twinseed needs an export linking run, task, operation, digests, decision and outcome, and a preview listing read from committed state.

## Product model and scope

Briarhedge is open source under the MIT license, released as git tags of this repository with a container image published by digest. There is no hosted service and no edition. It runs on one machine through Docker Compose, bound to loopback, at no cost.

`v1.0.0` includes:

- **The MCP endpoint** with three tools on a pinned copy of the shared Parcel Desk application: `read_receipt`, `check_patch` and `publish_preview`. Every call is authenticated, every call is decided by policy, and the decisions follow the brief's decision table.
- **The checker interface.** Reviewed configuration maps each project and environment to one checkout and one checker command. A bundled checker runs the nickname fixture's receipt check and answers pass or fail; a scripted checker supplies the other verdicts in tests; Latticevine's verifier status command can replace either.
- **The review page,** where a separate reviewer sees the stored diff, its digests, the test summary and the expiry, and approves or rejects.
- **The preview writer,** which consumes an approval and writes the preview in one transaction, and the **read-only preview listing** of operation ID, preview ID and patch digest, which is not an agent tool.
- **The decision log,** JSON Lines of identifiers, outcome codes and digests.
- **Policy replay and its report:** a fixed corpus of synthetic policy inputs evaluated against two pinned policy bundles, offline and in CI, with newly permitted actions flagged.
- **The Twinseed export** and the configuration that points the checker at Latticevine's verifier.
- **The release:** source, container image digests, Compose files, sample policies, the test matrix and a scrubbed audit walkthrough, from which a clean install reproduces the four-part demo through an MCP client.

The two shared messages Briarhedge decides, the checker response and the preview request with its answers, live in `groveworklabs/parcel-desk`, which this repository pins by tag. Their fields are settled there, not here.

The road to `v1.0.0` follows the trio's build order. `v0.1.0` stands alone on the pinned shared application. Expiry, concurrency and reconciliation follow, then one real path through Latticevine's adapter, then policy replay. Briarhedge is frozen and released first in the trio, once Twinseed's six governance cases pass against the real adapters.

After `v1.0.0`, as minor releases, each waiting for a named need:

- the extensions' hooks into the trio, such as a checker answering in the checker response for another sample application;
- the MCP tasks extension for pending reviews, once the Python SDK implements it;
- signed policy bundles;
- OAuth tokens from an authorization server in place of configured bearer tokens.

## Guarantees

These six hold at every release. Each is enforced by a test, and the pull request template asks the reviewer to check them.

1. **No preview without a fresh pass and a fresh allow.** A preview is written only after, in the same call, the checker has answered pass with the same patch and evidence digests the approval is bound to, and OPA has answered allow under the policy revision the approval is bound to. A missing, malformed, undefined or unavailable answer from either, or a verdict the gateway does not recognise, blocks the action, leaves the approval unconsumed, and is recorded as an operational error, separately from a denial.
2. **An approval authorises exactly one stored action, once.** It is bound to the canonical action record (principal, tool, normalised arguments, project, environment, operation ID, patch digest and evidence digest), the policy revision, the reviewer and an expiry counted from the request on the server's clock. Any difference voids it. It is consumed in the same PostgreSQL transaction that inserts the preview, and can never be consumed twice.
3. **One preview per operation.** Retrying a completed operation, including after a lost response and including ten concurrent retries, returns the existing preview's ID to a caller with access to it and writes nothing. A rejection is final for its operation.
4. **The agent supplies no evidence and approves nothing.** The agent's identity comes from the credential on each request, mapped to a principal by reviewed configuration; its tools take a project and an operation and no digest, verdict, diff or path. Reviews happen in a separate service under a separate credential, and a principal can never review its own request.
5. **Simulation changes nothing.** Policy replay reads a corpus and two policy bundles and writes only its report: the database, the decision log and the preview listing are the same before and after it.
6. **Logs hold identifiers, not content.** The decision log and the Twinseed export carry allowlisted identifiers, outcome codes and digests only. Patch text, test output, receipt contents and prompts never appear in them; the stored copy of a patch stays in the database.

## Architecture and data model

Four processes run on one machine: the gateway, the review service, OPA and PostgreSQL. The checker is a command the gateway runs; the agent never reaches the checker, OPA or the database.

```mermaid
flowchart LR
    Agent["MCP client<br>(agent or Latticevine adapter)"] -- "bearer token, tool call" --> GW["Gateway<br>MCP endpoint"]
    GW -- "runs, per call" --> CK["Checker command<br>(bundled, scripted or Latticevine status)"]
    CK -- "reads" --> CO["Checkout<br>(export of parcel-desk app/ at a pinned tag)"]
    GW -- "input, provenance" --> OPA["OPA server<br>policy bundle"]
    GW -- "one transaction per dispatch" --> PG[("PostgreSQL")]
    GW -- "identifiers and digests" --> LOG["Decision log<br>JSON Lines"]
    Reviewer -- "reviewer credential" --> RV["Review service<br>FastAPI pages"]
    RV --> PG
    RV -- "read-only" --> LIST["Preview listing"]
    LIST -. "read by" .-> TS["Twinseed"]
    Replay["Replay command"] -- "corpus + two bundles" --> REPORT["Comparison report"]
```

- **The gateway** owns the MCP endpoint, the canonical action record, the calls to the checker and OPA, the preview writer and the decision log. For each call it authenticates the request, builds the action record from the principal, tool, normalised arguments, project, environment and operation ID, asks the checker where the tool needs evidence, and sends OPA the record, the evidence verdict and digests, the state of any approval, and the decision time. It never caches an answer from either.
- **OPA** owns the decision: allow, deny or review, with a reason. The bundle holds the Rego rules and the reviewed membership and capability data, and its revision is the policy revision recorded with every decision.
- **The review service** owns the reviewer's pages and the read-only preview listing. Approving records consent and dispatches nothing. The caller repeats `publish_preview` under the same operation ID, and the gateway revalidates and dispatches; it never calls the client and resumes no workflow.
- **The replay command** owns policy simulation. It never connects to the database or the gateway.

### Entities

- **Action record:** one proposed action, immutable once written: principal, tool, normalised arguments, project, environment, operation ID, patch digest and evidence digest.
- **Stored copy:** the patch and bounded test summary the checker returned, beside its action record. The patch digest is recomputed over this copy, the reviewer sees it, and the preview is rendered from it.
- **Decision:** one evaluation of one action record: its ID, outcome, reason, policy revision and time. Operational errors are recorded as their own outcome, never as denials.
- **Review request:** a pending request for one action record, with its request ID, the policy revision, and its expiry. Repeating the call while it is pending returns the same request. After expiry, a new request for the same operation may open while its digests are unchanged.
- **Approval:** a reviewer's decision on one review request: the reviewer, approve or reject, the time, and whether it has been consumed.
- **Preview:** the effect, written once per operation, referencing the approval it consumed and carrying the operation ID, preview ID and patch digest that the listing publishes.

### Constraints that enforce the guarantees

- The preview table has a unique operation ID and a unique approval reference, so a second preview for an operation, or a second use of an approval, cannot commit (guarantees 2 and 3).
- A dispatch locks its operation, asks the checker and OPA afresh, checks the approval is unconsumed, unexpired and bound to identical facts, then marks it consumed and inserts the preview, all in one transaction. Concurrent retries wait on the lock and then find the committed preview (guarantees 1, 2 and 3).
- An approval's reviewer must differ from the action record's principal (guarantee 4).
- Action records, stored copies, decisions and previews are never updated or deleted by the application.

## Non-goals for v1.0.0

- An identity provider, an OAuth authorization server, or user management beyond two configured agent identities and one reviewer account.
- A universal MCP proxy. Briarhedge serves its own three tools and forwards nothing to other servers.
- A production compliance service, multi-tenant teams or role hierarchies.
- Governing actions outside the gateway. Only the gateway can invoke the bundled preview writer.
- Publishing to production, handling customer data, or exactly-once execution for arbitrary downstream tools.
- A two-person control when one person operates both the agent and the reviewer account. The documentation calls that a confirmation.
- An agent loop or any model call. Latticevine owns the trio's agent loop, and the demo uses a scripted MCP client.
- Defining, renaming or settling the fields of the shared messages. `parcel-desk` records them, under the process that project's documents describe.
- A hosted service, or network access beyond loopback.
