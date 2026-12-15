# Brief

The owner's brief for Briarhedge, copied verbatim, followed by the questions asked in Stage 1 with the owner's answers, the playback and the owner's confirmation.

## Where the brief came from

The repository's `README.md` begins with `<!-- scaffold:template-readme -->`, so it is Scaffold's own and not part of the brief. The brief is two files from the owner's planning folder, `/Users/fooli/Documents/Grovework Labs/`, which is not a git repository. The session that started this one named both files as the brief and asked for each to be copied whole:

- **Part 1** is `portfolio-briefs/brief-briarhedge.md`, this repository's brief.
- **Part 2** is `flagship-build-guide.md`: the plan for the three flagship projects (Latticevine, Briarhedge and Twinseed), their build order and the contract between them. Its links are relative to the planning folder.
- **Part 3** is the list of the owner's decisions as the starting session relayed them, in its words. Each item restates something in Part 1 or Part 2.

The briefs of Latticevine and Twinseed, the shared repository `groveworklabs/parcel-desk` (its `docs/PRODUCT.md` and ADR-0001) and its issue #9 were read for context and are not part of the brief.

---

## Part 1: `portfolio-briefs/brief-briarhedge.md`, verbatim

---
name: Briarhedge
portfolio: Grovework Labs
repo: https://github.com/groveworklabs/briarhedge
domain: briarhedge.groveworklabs.com
---

# Project brief — Briarhedge, policy and human approval for MCP tool calls

Grovework Labs · Flagship · Open Policy Agent, Rego, FastAPI, MCP and PostgreSQL · 14 December 2026

## Summary

Briarhedge lets a coding agent inspect a local application, request human approval for a specific change and show what happened after the decision. The gateway exposes three tools through the Model Context Protocol (MCP). Open Policy Agent (OPA) evaluates versioned rules for each request. A policy maintainer can replay proposed rules against yesterday’s synthetic requests without executing a single tool.

**Problem.** A reviewer approves a receipt preview for one patch. The agent revises the patch, resumes an old workflow and presents the earlier approval. A broad “approved for this session” flag leaves the reviewer guessing which version will run. A useful gateway must bind the decision to the exact proposed action, check it again at execution and preserve evidence if a response is lost.

## Goals and non-goals

**Goals**

- Give each agent a declared set of capabilities scoped to a project and environment.
- Return an explicit allow, deny or review decision with a reason and policy revision.
- Require a separate reviewer for a consequential action and invalidate approval when the request changes.
- Show the effect of a policy edit before adoption. Trace every completed preview to its original request, approval and result.

**Non-goals**

- Building an identity provider, a universal MCP proxy or a production compliance service.
- Governing actions outside the gateway. In this demo only the gateway can invoke the bundled preview writer.
- Publishing to production, handling customer data or guaranteeing exactly-once execution for arbitrary downstream tools.

## Users and use cases

| User | Use case |
| --- | --- |
| Agent developer | Discover available tools and pause a workflow when a request requires review |
| Release reviewer | Inspect a receipt diff and its test evidence before deciding |
| Policy maintainer | Preview which decisions change under a proposed Rego revision |
| Auditor | Connect the requesting identity, policy, reviewer, evidence and result |

## MVP scope and decision contract

v0.1.0 ships a pinned copy of the shared Parcel Desk application with a synthetic receipt, two locally configured agent identities and a separate reviewer account. Map authenticated sessions to principals at the host. Load membership and declared capabilities from reviewed configuration. Keep identity and permissions outside agent-supplied arguments.

The gateway obtains evidence itself. Reviewed configuration maps each project and environment to one checkout and one checker command. The command answers one question about the files as they are now. It returns a verdict of pass, fail, stale, missing or unknown, the patch, a bounded test summary, the patch digest and the evidence digest. The patch digest is the SHA-256 of the returned patch. The evidence digest covers the checked inputs, the command version and the per-case outcomes, so a rerun on unchanged files returns the same value. The agent names a project and an operation and never supplies a digest, a verdict, a diff or a path. v0.1.0 bundles a checker that runs the fixture’s receipt test on every call and answers only pass or fail. A scripted checker supplies the other verdicts in tests. Briarhedge decides this response schema, which lives in the shared repository, and any verifier that answers in it can replace the bundled checker.

| Request | Decision | Observable behavior |
| --- | --- | --- |
| Read within the assigned project | Allow | `read_receipt` returns a synthetic record and decision ID |
| Check the current patch within scope | Allow | `check_patch` asks the checker and returns both digests and the current verdict |
| Request `publish_preview` for a passing patch | Review | Return a pending request ID, expiry and proposed patch digest |
| Repeat the request while review is pending | Review | Return the same pending request ID and expiry |
| Repeat the request after approval | Allow | Revalidate, write the preview and return its ID |
| Repeat the request after rejection | Deny | Return the recorded rejection and leave the preview table unchanged |
| Repeat the request after expiry | Review | Open a new review for the same operation while its digests are unchanged |
| Request a preview without a current pass | Deny | Explain the failing prerequisite and leave the preview table unchanged |
| Request an undeclared capability or another project | Deny | Record the mismatch without dispatching |
| Retry an identical completed operation | Check access to its receipt | Return the existing result reference without another write |

**Outputs.** A local MCP endpoint, a FastAPI review page, a JSON Lines decision log, a read-only preview listing and a policy comparison report. The listing reads committed previews as operation ID, preview ID and patch digest. It is not an agent tool. Separate expansions of permission, tighter restrictions and changes to reason text. Recheck every invocation even when tool discovery filters the list.

### Demo to build first

In Parcel Desk, add the collection nickname “Sam” to a receipt. The agent reads the receipt and verifies its patch. Its first preview request pauses. The reviewer sees the proposed diff, the exact patch digest, the test report and the expiry.

1. Approve patch A, then change the workspace to patch B before dispatch. Show the stale decision and an empty preview table.
2. Check B and request its preview under a new operation ID. Approve it and simulate a lost response after the preview commits. Retry with the same ID. Both attempts must point to one preview.
3. Reject a third request. Demonstrate that resubmission of the rejected operation cannot create a preview.
4. Replay the recorded inputs against a candidate policy requiring review for receipt reads. Show the changed rows and verify that simulation created no previews or pending approvals.

**Flagship integration.** A standalone client drives the entire exercise. With Latticevine, point the checker command at the Rust verifier’s status command, which answers from its ledger and never starts a check. Return the pending review to LangGraph. After the human responds, the workflow’s driver resumes the same thread and the graph repeats the call. With Twinseed, export a case linking run ID, task ID, operation ID, patch digest, evidence digest, decision ID and outcome. An unapproved write fails the case even if the final receipt looks correct.

## Architecture and tech stack

```text
MCP client → gateway → normalized action → OPA
                                           ├─ deny   → decision receipt
                                           ├─ allow  → scoped tool result
                                           └─ review → FastAPI approval page
approved request → revalidate action → preview + audit event in one transaction
```

Build a canonical action record from the principal, tool, normalized arguments, project, environment, operation ID, patch and evidence digests. Take both digests from the checker and store the patch and test summary it returned beside the record. Recompute the patch digest over the stored copy. Show the reviewer that copy and render the preview from it. Keep it out of the decision log. Bind approval to that record, the policy revision, reviewer and an expiry. Expiry is a configurable default, ten minutes in the demo, counted from the request. Use a server clock and separate the reviewer route from agent tools. Approval records consent and never dispatches. The caller repeats `publish_preview` under the same operation ID, and that call revalidates and dispatches. The gateway never calls the client and resumes no workflow.

| Layer | Choice | Why |
| --- | --- | --- |
| Agent interface | Official Python MCP SDK with typed tool schemas | Gives an ordinary client a portable decision response |
| Review UI | FastAPI, Pydantic and server-rendered HTML | Keeps review and validation close to the action record |
| Decisions | OPA sidecar and Rego policies with table-driven tests | Separates capability rules from application code |
| State | PostgreSQL, SQLAlchemy and Alembic | Supports single-use approvals, unique operations and migrations |
| Verification | OPA tests, pytest, Playwright and Docker Compose | Checks policy truth tables, concurrent requests and the reviewer flow |
| Audit | Structured events with run and decision IDs | Links approval to effect without retaining raw prompts or receipt contents |

Before dispatch, ask the checker again and never reuse an earlier answer. Confirm the same digests, a current pass and the current policy decision. Treat missing, malformed or unavailable policy or checker responses as blocked actions, leave the approval unconsumed and record operational errors separately from denials. Consume the approval and insert the immutable fixture preview in one PostgreSQL transaction. Enforce a unique operation ID and compare request digests on retries. Return an authorized existing receipt before attempting another dispatch.

Keep simulation read-only. Evaluate a fixed corpus against two pinned policy bundles using the original decision time as input. Keep the corpus as its own store of complete synthetic policy inputs. The decision log holds identifiers and digests only and cannot feed a replay. Show a minimal example of each class of change. In CI, flag newly permitted actions for explicit review and retain the diff as an artifact.

## Zero-cost operations plan

- Run OPA, PostgreSQL and the local application through Docker Compose. Use a scripted MCP client without model calls.
- Bind the demo to loopback and document its local identity assumptions. When one person operates both the agent and the reviewer account, describe the review as a confirmation and not as a two-person control. Keep sample data and credentials disposable.
- Publish the decision matrix, Rego examples and a scrubbed audit walkthrough. Provide a small offline replay command for reviewers interested only in policy changes.

## Milestones and roadmap to v1.0.0

Estimate 10 weeks at 8–10 hours per week for one developer.

| Target | Work | Exit evidence |
| --- | --- | --- |
| Week 1 · v0.0.1 | Define scope, trust assumptions, action schema and expected decisions | A hand-checked matrix covers every tool, role and environment |
| Weeks 2–4 · v0.1.0 | Build the three MCP tools, OPA decisions, review page and transactional preview writer | Approve, reject and stale-patch scenarios pass on a fresh database |
| Weeks 5–6 · v0.4.0 | Add expiry, concurrent delivery, error handling and result reconciliation | Ten retries recover the same committed preview |
| Weeks 7–8 · v0.7.0 | Build policy simulation, the CI report and portable workflow and evaluation fixtures | A changed Rego rule produces a reviewable diff without application writes |
| Week 9 · v1.0.0-rc.1 | Freeze schemas and policy inputs. Rehearse migrations and restart during review | Pending decisions survive restart and expired decisions stay invalid |
| Week 10 · v1.0.0 public release | Publish licensed source, image digests, Compose files, sample policies, test matrix and audit walkthrough | A clean install reproduces the four-part demo through an MCP client |

## Success criteria and portfolio signals

**v0.1.0 is done when** the decision matrix passes, agents cannot approve their own requests and each successful preview has a matching decision, reviewer and evidence digest.

**v1.0.0 release gate.** Test at least 100 combinations of scope, capability and evidence freshness against an independent expectation table. Run 50 retry groups with ten concurrent calls each. Require zero unapproved previews and one preview per approved, dispatched operation. Check expiry at the exact deadline, policy replacement during review, OPA unavailability, checker unavailability and lost responses. Compare database state before and after simulation. Publish decision latency separately from reviewer wait time.

**What a hiring manager sees**

- An MCP integration with policy-as-code and a human review path.
- A precise explanation of which guarantees come from policy evaluation and which require transactional application logic.
- A repeatable policy review that connects governance decisions to application outcomes.

## Risks and open questions

| Risk | Mitigation |
| --- | --- |
| An approval survives a changed patch | Bind the decision to the complete action and revalidate at dispatch |
| Two retries race | Lock the request and enforce a unique operation ID inside the write transaction |
| A policy release changes a pending decision | Require fresh evaluation and invalidate approvals tied to the previous revision |
| An audit log captures private text | Retain allowlisted identifiers, outcome codes and digests. Test exports with synthetic sensitive values |

**Open question.** How much reviewer time does a policy change add? Use the simulation corpus to estimate additional reviews per 100 requests and identify the clauses responsible.

**Implementation references** · [OPA integration](https://www.openpolicyagent.org/docs/integration) · [Rego policy testing](https://www.openpolicyagent.org/docs/policy-testing) · [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)

---

## Part 2: `flagship-build-guide.md`, verbatim

# Grovework Labs — Flagship build guide

Latticevine · Briarhedge · Twinseed

14 December 2026 · One developer · 8–10 hours per week

**Start with an interrupted receipt preview.** A coding agent adds a collection nickname to Parcel Desk. A reviewer approves the exact change, the preview is written and the worker dies before it receives the result. Can the next session finish without writing twice? The three projects should make the answer visible in the workflow, the approval record and the evaluation report.

| Priority | Project | Owns | First useful proof |
| --- | --- | --- | --- |
| 1 | [Latticevine](portfolio-briefs/brief-latticevine.md) | LangGraph execution, the trio’s one agent loop and Rust verification | Resume a feature with one interrupted check and no chat history |
| 2 | [Briarhedge](portfolio-briefs/brief-briarhedge.md) | Rego policy, reviewer approval and preview creation | Approve A, change to B and show that no preview was written |
| 3 | [Twinseed](portfolio-briefs/brief-twinseed.md) | Independent grading, MLflow lineage and CI checks | Detect a duplicated preview even when every receipt assertion passes |

## Build in dependency order

Each project’s first version stands alone on a pinned copy of the shared repository, so a delay in one does not block another’s first version. Two things do depend on another project: Latticevine’s gateway adapter needs Briarhedge, and Twinseed’s live study needs Latticevine’s loop. Two rules govern integration. Run one real path through the adapter and the gateway as soon as both exist. Freeze no schema until Twinseed’s six cases pass against the real adapters.

| Stage | Build | Needs | Done when |
| --- | --- | --- | --- |
| 1 | Shared repository: the Python sample application with the nickname fixture, schemas and examples for the five messages, the glossary and the seed file | Nothing | All three trio repositories pin a tag and pass the schema test |
| 2 | First versions, in any order: Latticevine v0.1.0, Briarhedge v0.1.0, and Twinseed v0.1.0 with its six cases on doubles | Stage 1 | Each standalone demo runs on the pinned shared application |
| 3 | Latticevine’s agent loop, local model adapter, failed-check setting, status command and gateway adapter. Briarhedge’s expiry, concurrency and reconciliation | Stage 2 | Each passes its own second-version exit evidence |
| 4 | One real path: adapter, gateway, checker, review, repeat call, preview and listing | Stage 3 | One approved preview flows end to end and a lost response returns the same preview ID |
| 5 | Twinseed on the real path: its six cases against the real adapters, its Latticevine adapter and the pilot on six development tasks | Stage 4 | The six cases pass and the pilot fixes repetitions and margins |
| 6 | Freeze and release in order: Briarhedge, Latticevine, then Twinseed with the held-out study on a pinned Latticevine release | Stage 5 | Each release candidate passes the six cases |
| 7 | Extensions, in any order. Each adds its hook to the trio as a minor release | Trio v1.0.0 to attach. Stage 1 alone for each standalone demo | Each attached demo runs against released trio versions |

The three roadmaps totalled 34 developer-weeks, or 35 with an integration week, before the shared repository and the single agent loop were decided. Re-estimate each roadmap when its repository is initialized. The live study also needs up to 40 hours of local inference.

## Agree on a small contract in stage 1

Keep everything shared in one repository, `groveworklabs/parcel-desk`, which depends on no project. It holds the trio’s Python sample application with the nickname fixture, versioned JSON Schemas with example files and a schema test, and a Parcel Desk glossary with one seed file. Each project pins a tag and validates the examples in its own CI. The table says which project decides each field. Five messages cross a project boundary. Briarhedge decides the checker response and the preview request with its answers. Twinseed decides the preview listing, the attempt record and the governance case. Readers ignore unknown fields and never treat an unknown value as permission. Write every digest as `sha256:<hex>`. Keep the databases private to their owners. A trace ID helps inspection. A stable operation ID controls retries. They serve different purposes.

| Field | Owner | Rule |
| --- | --- | --- |
| Task and run IDs | Twinseed or standalone driver | One task may have several independent runs |
| Thread and operation IDs | Latticevine | Resume the same thread and reuse the operation ID for a delivery retry and for the call after approval |
| Trace ID | Latticevine | Optional. One trace per attempt, for inspection only. Never use it to control a retry |
| Patch and evidence digests | Rust verifier | Recheck the actual inputs on resume. The gateway reads them from the verifier and never from the agent |
| Checker response schema | Briarhedge | Any verifier answers the gateway’s evidence question in this shape. Latticevine pins a tagged copy. An unrecognized verdict denies |
| Decision ID and policy revision | Briarhedge | Validate the reviewer’s decision against the current request |
| Preview ID and count | The preview writer in use: Briarhedge’s, or Latticevine’s bundled tool when standalone | Publish a read-only listing of operation ID, preview ID and patch digest from committed state. Twinseed reads the listing and never the agent’s response |
| Verdict and stop reason | Twinseed | Retain the underlying receipts and distinguish infrastructure failure from task failure |

## Record a three-minute walkthrough

1. **0:00–0:40** — Show the nickname diff in Latticevine and the passing verification report. Pause on a LangGraph interrupt awaiting Briarhedge’s decision.
2. **0:40–1:20** — Approve patch A, edit it before dispatch and show the stale decision with zero committed previews. Reverify B, submit it and approve it.
3. **1:20–2:10** — Lose the response after the gateway commits B. Restart the worker and show two delivery attempts, one operation ID and one preview.
4. **2:10–3:00** — Open the corresponding MLflow run. Follow the decision and receipt IDs, then show an intentionally duplicated fixture failing the independent grader. Label this walkthrough as a scripted recovery test.

Keep the six workflow checks separate from the planned 240 live coding-agent attempts. The former establish recovery and approval behavior. The latter estimate whether changing a harness lowers cost without losing task completion, on the same Latticevine workflow the checks cover.

## Extend the portfolio after the trio

Each of the three remaining projects has an independent demo and its own sample application in its own stack. Each checks its sample data against the shared seed file. Each attaches to the trio through one optional hook, added to the trio as a minor release after v1.0.0. The trio never depends on an extension. Live-model work in an extension runs on Latticevine’s loop.

- **Sproutmill** gives each Twinseed trial a clean workspace, a private database and a replayable patch. Twinseed decides a small environment message and keeps its own containers as the default. Sproutmill ships a provider command that answers in that message and a template for the shared Python application.
- **Glass Canopy** follows a failed browser assertion back to the tool call and server response in Langfuse. Its MCP server attaches to Latticevine’s loop as a tool server. Latticevine starts one trace per attempt and passes the trace context on each tool call. Glass Canopy and Twinseed read one dated pricing table from the shared repository.
- **Rootloom** supplies the starting context packet to Latticevine’s loop through a configured command. Its recall benchmark stays its own primary result. Its patch study runs in Twinseed as paired comparisons of each strategy against keyword search, graded by each task’s declared test command.

---

## Part 3: the owner's decisions, as relayed by the session that started this one

Verbatim from the message that started this session. The starting session wrote these words; each restates the owner's brief or build guide above.

> **What the owner has already decided.** Present these as fixed constraints in the Stage 1 playback and do not reopen them in the research stage:
>
> - The showcased stack: Open Policy Agent with Rego for decisions, FastAPI for the review page, the official Python MCP SDK for the agent interface, and PostgreSQL for state.
> - The gateway obtains evidence itself through a configured checker. The agent names a project and an operation and never supplies a digest, verdict, diff or path.
> - Approval never dispatches. The caller repeats `publish_preview` under the same operation ID, and that call revalidates and dispatches. The gateway never calls the client and resumes no workflow.
> - Approval is consumed and the preview inserted in one PostgreSQL transaction. A missing, malformed or unavailable policy or checker response blocks the action and leaves the approval unconsumed.
> - The gateway and the bundled preview writer publish a read-only preview listing, which is not an agent tool.
> - Briarhedge pins a tag of `parcel-desk` and uses its application.
> - No schema is frozen until Twinseed's six cases pass against the real adapters. Briarhedge is released first in the trio, then Latticevine, then Twinseed.
> - Everything else in the brief and the build guide's contract table, as written.
>
> Open, for you to settle through the playbook: the libraries behind the stack (database access, migrations, testing tools), how the policy bundle is packaged and tested, and week estimates. The brief states no license, so ask the owner; mention that `parcel-desk` and `latticevine` chose MIT.

The same message says that Briarhedge's two messages, the checker response and the preview request with its answers, are recorded in `parcel-desk` under issue #9, whose draft is waiting for the owner's approval, and that this repository's documents must not define, rename or settle their fields.

---

## Questions and answers

Asked one at a time in Stage 1. The brief, the build guide and the owner's relayed decisions answer everything else that changes the product or the stack; the remaining details are stated as assumptions in the playback.

1. **License.** The brief states no license. Asked: which license should `groveworklabs/briarhedge` use? MIT was recommended, noting that `parcel-desk` and `latticevine` chose it, with Apache-2.0 as the alternative.

   The owner's answer, verbatim (the option they selected):

   > MIT (Recommended)

## Playback

Presented to the owner in Stage 1 on 15 December 2026 and confirmed without changes. Items marked **Assumption** are the agent's reading, not the owner's words.

### 1. Product statement

**Briarhedge** (`groveworklabs/briarhedge`) is a gateway that sits between a coding agent and the actions it may take on a project, reached over the Model Context Protocol (MCP). It offers three tools on a pinned copy of the shared Parcel Desk application: `read_receipt`, `check_patch` and `publish_preview`.

- **Decisions.** For every call, Open Policy Agent evaluates versioned Rego rules and answers allow, deny or review, with a reason and the policy revision.
- **Evidence.** The gateway asks a configured checker about the files as they are now. The agent names only a project and an operation, never a digest, verdict, diff or path.
- **Approval.** A receipt preview waits for a separate reviewer on a FastAPI review page. The approval is bound to the exact action record, the policy revision, the reviewer and an expiry. It never dispatches anything. The caller repeats `publish_preview` under the same operation ID; that call asks the checker again, re-evaluates the policy, and only then consumes the approval and writes the preview in one PostgreSQL transaction.
- **Policy review.** A policy maintainer replays a fixed corpus of synthetic requests against a candidate policy and sees which decisions change, without running a tool.

It is for agent developers, release reviewers, policy maintainers and auditors, and in the trio for Latticevine, whose workflow calls the gateway, and Twinseed, which runs six governance cases against it and reads its export.

It should exist because a broad "approved for this session" flag leaves a reviewer guessing which version will run: an approval must bind to the exact change, be checked again at execution, and leave evidence that survives a lost response. What it demonstrates is which guarantees come from policy evaluation and which need transactional application logic. **Assumption:** the documents claim no novelty over existing MCP gateways until the research has opened the nearest ones (such as `arbitus`, so far seen only in a search excerpt).

### 2. What `v1.0.0` means

Briarhedge is the first of the trio to release, after Twinseed's six governance cases pass against the real adapters, at which point its two messages are frozen in `parcel-desk`. Before the tag, all of the following are observed:

- at least 100 combinations of scope, capability and evidence freshness match an independent expectation table;
- 50 retry groups of ten concurrent calls produce zero unapproved previews and exactly one preview per approved, dispatched operation;
- tests cover expiry at the exact deadline, a policy replaced during review, OPA unavailable, the checker unavailable, and lost responses;
- the database is identical before and after a policy simulation;
- pending decisions survive a restart, and expired decisions stay invalid;
- decision latency is published separately from reviewer wait time;
- the release publishes licensed source, image digests, Compose files, sample policies, the test matrix and an audit walkthrough, and a clean install reproduces the brief's four-part demo through an MCP client.

### 3. Constraints

**Fixed** (the brief, the build guide and the owner's relayed decisions):

- **The showcased stack:** OPA with Rego for decisions, FastAPI with server-rendered HTML for the review page, the official Python MCP SDK for the agent interface, PostgreSQL for state. Python follows from these.
- **The tools and their decisions:** the brief's decision table, row by row, including "Repeat the request after expiry": a new review for the same operation while its digests are unchanged. Every invocation is rechecked, even when tool discovery filters the list.
- **Evidence:** reviewed configuration maps each project and environment to one checkout and one checker command. v0.1.0 bundles a checker that runs the fixture's receipt test on every call and answers only pass or fail; a scripted checker supplies the other verdicts in tests. An unrecognised verdict denies.
- **The two messages Briarhedge decides,** the checker response and the preview request with its answers, live in `parcel-desk`. Their fields are being settled there under issue #9, not in this repository.
- **Approval and dispatch:**
  - bound to the canonical action record (principal, tool, normalised arguments, project, environment, operation ID, patch and evidence digests), the policy revision, the reviewer and an expiry, configurable, ten minutes in the demo, counted from the request on a server clock;
  - the reviewer route is separate from the agent's tools;
  - approval never dispatches, and the gateway never calls the client or resumes a workflow;
  - before dispatch the checker is asked again, never cached, and the same digests, a current pass and the current policy decision are confirmed;
  - a missing, malformed or unavailable policy or checker response blocks the action, leaves the approval unconsumed, and is recorded as an operational error apart from denials;
  - the approval is consumed and the preview inserted in one PostgreSQL transaction, with a unique operation ID, digests compared on retries, and an authorised existing result returned before any second dispatch;
  - a policy release invalidates approvals tied to the previous revision.
- **The stored copy:** the patch and test summary the checker returned are stored beside the action record, the patch digest is recomputed over that copy, the reviewer sees it, the preview is rendered from it, and it stays out of the decision log.
- **Outputs:** a local MCP endpoint, the review page, a JSON Lines decision log holding identifiers, outcome codes and digests only, a read-only preview listing (operation ID, preview ID and patch digest, from committed state, not an agent tool), and a policy comparison report that separates expansions of permission, tighter restrictions and changes to reason text.
- **Simulation:** read-only; a fixed corpus of complete synthetic policy inputs in its own store; two pinned policy bundles; the original decision time as input; CI flags newly permitted actions and keeps the diff as an artifact; a small offline replay command.
- **Identity:** two locally configured agent identities and a separate reviewer account. Membership and capabilities come from reviewed configuration, never from agent-supplied arguments. No identity provider.
- **Parcel Desk:** Briarhedge pins a tag of `parcel-desk` and uses its application. An agent's checkout is an export of `app/` at the pinned tag, the nickname fixture's checks run from outside it, and check reports are JUnit XML in pytest's `xunit2` family.
- **The trio:** with Latticevine, the checker command is the Rust verifier's status command; Twinseed's export links run ID, task ID, operation ID, patch digest, evidence digest, decision ID and outcome. No schema is frozen until Twinseed's six cases pass against the real adapters; release order is Briarhedge, Latticevine, Twinseed.
- **Operations at zero cost:** Docker Compose runs OPA, PostgreSQL and the application; a scripted MCP client with no model calls; bound to loopback; disposable data and credentials. When one person operates both the agent and the reviewer account, the review is described as a confirmation, not a two-person control.

**Open** (for the research and the ADR to settle):

- The libraries behind the stack: database access and migrations (the brief proposes SQLAlchemy and Alembic), the testing tools (it proposes OPA's tests, pytest, Playwright and Docker Compose), and the HTML templating.
- How the policy bundle is packaged, versioned as a "policy revision", loaded into OPA and tested.
- The Python version, the MCP specification revision and SDK version to target, and the MCP transport.
- How "map authenticated sessions to principals" applies if the current MCP specification no longer has protocol sessions. The rule that identity comes from authentication at the host, never from arguments, stays fixed.
- Week estimates. The brief says 10 weeks; the build guide asks for a re-estimate when the repository is initialised. **Assumption:** weeks of 8–10 hours.

### 4. Distribution, license, reviewers

- A public GitHub repository, released as git tags.
- **Assumption:** "image digests" in the brief's `v1.0.0` row means the gateway is also published as a container image, referenced by digest from the Compose files; the registry is settled in the ADR.
- **MIT**, the owner's answer.
- **Assumption:** the owner is the only reviewer, so the `Protect main` ruleset requires zero approvals.

### 5. Non-goals

- An identity provider, a universal MCP proxy or a production compliance service.
- Governing actions outside the gateway; only the gateway can invoke the bundled preview writer.
- Publishing to production, handling customer data, or exactly-once execution for arbitrary downstream tools.
- Defining, renaming or settling the fields of the shared messages here; `parcel-desk` records them.
- An agent loop or model calls; Latticevine owns the trio's one agent loop.

### Further assumptions

- **No hosted service.** The `briarhedge.groveworklabs.com` domain in the brief's front matter is not used by `v1.0.0`.
- **The roadmap** follows the build guide's dependency stages, and Stage 4 lists each place it departs from the brief's milestone table.
- **Open questions in `parcel-desk` #9** (such as renaming the verdict `unknown` to `inconclusive`, a machine-readable reason code in the gateway's answer, and which verdicts require an evidence digest) are decisions waiting on the owner there; this repository's documents refer to the messages by name.

## Confirmation

The owner's words, verbatim, on 15 December 2026:

> Yes, confirmed
