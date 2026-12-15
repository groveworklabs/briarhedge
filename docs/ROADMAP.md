# `Briarhedge` — Roadmap to `v1.0.0`

All work toward General Availability is tracked under the single **`v1.0.0` GitHub Milestone**, organized into **6 vertical phases** (`v0.1.0` → `v1.0.0`) using GitHub Parent Issues (`epic`) and native Sub-Issues.

Each phase ships runnable, tested, documented software rather than disconnected horizontal layers.

```mermaid
flowchart LR
    M1["v0.1.0\nStandalone approval demo"] --> M2["v0.2.0\nExpiry, concurrency and recovery"]
    M2 --> M3["v0.3.0\nPolicy replay"]
    M3 --> M4["v0.4.0\nOne real path with Latticevine"]
    M4 --> M5["v0.5.0\nTwinseed's governance cases on the real path"]
    M5 --> M6["v1.0.0\nFreeze and release"]
```

---

## Phase 1 — `v0.1.0`: Standalone approval demo

**Goal:** A reviewer approves or rejects one exact receipt preview requested over MCP, and a patch changed after approval writes nothing.

### Sub-Issues
- Scaffold the repository, dev environment and CI
- Write the decision matrix and its expectation table
- Pin parcel-desk and read its messages
- Create the database schema and roles
- Build, load and test the policy bundle
- Authenticate agents and load reviewed configuration
- Run checks in an isolated checker runner
- Serve read_receipt and check_patch
- Hold publish_preview for review
- Dispatch an approved preview in one transaction
- Review a pending preview on the review page
- Publish the read-only preview listing
- Write the decision log from committed rows
- Script the standalone demo

### Exit Criteria
- On a fresh database, a scripted MCP client reads the seeded receipt, checks patch A, requests its preview and receives a pending review with its ID, expiry and patch digest.
- After the reviewer approves patch A and the workspace changes to patch B, the repeated call is denied as stale and the preview listing is empty.
- Patch B, checked and requested under a new operation ID and approved, produces exactly one preview, which the listing shows with its operation ID, preview ID and patch digest.
- A rejected request, repeated, returns the recorded rejection and the preview table stays unchanged.
- An agent credential cannot sign in to the review service, and the gateway's database role cannot record an approval.
- Every successful preview has a matching decision, reviewer and evidence digest in the decision log.

---

## Phase 2 — `v0.2.0`: Expiry, concurrency and recovery

**Goal:** An agent that loses a response, retries concurrently or comes back after expiry or a policy change gets exactly one preview or a fresh review, never a second write.

### Sub-Issues
- Expire reviews at their deadline
- Void approvals when the policy revision changes
- Return one preview to concurrent and lost-response retries
- Block on policy, checker and database failures
- Keep pending reviews across restarts

### Exit Criteria
- Ten retries after a lost response recover the same committed preview ID.
- Fifty retry groups of ten concurrent calls produce zero unapproved previews and exactly one preview per approved, dispatched operation.
- An approval used one second before its deadline dispatches, and one used at the deadline opens a new review.
- Replacing the policy bundle during a review voids the approval, and the next call opens a new review under the new revision.
- With OPA stopped, the checker timing out or the checker answering malformed output, the action is blocked, the approval stays unconsumed and an operational error is recorded.
- Pending reviews survive a restart of every service, and expired ones stay invalid.

---

## Phase 3 — `v0.3.0`: Policy replay

**Goal:** A policy maintainer sees which recorded decisions a candidate policy would change, without executing a tool or writing to the database.

### Sub-Issues
- Record a synthetic policy corpus
- Compare two policy bundles over the corpus
- Report policy changes in CI
- Add the policy replay demo

### Exit Criteria
- Replaying the corpus against a candidate policy that requires review for receipt reads shows the changed rows, classified as permission expansions, restrictions or reason changes.
- The database, decision log and preview listing are byte-for-byte the same before and after a replay.
- A pull request that changes a Rego rule gets a CI report of the changed decisions, with newly permitted actions listed in their own section.

---

## Phase 4 — `v0.4.0`: One real path with Latticevine

**Goal:** Latticevine's workflow requests a preview through its gateway adapter, with its verifier's status command as the checker, and a lost response returns the same preview ID.

### Sub-Issues
- Use Latticevine's verifier status command as the checker
- Run one approved preview through Latticevine's adapter

### Exit Criteria
- One approved preview flows end to end: Latticevine's adapter, the gateway, the verifier status command, the review, the repeated call, the preview and the listing.
- A response lost after the preview commits is recovered by Latticevine's repeated call with the same preview ID.
- A status answer other than pass returns the call to Latticevine's own verification without opening a review.

---

## Phase 5 — `v0.5.0`: Twinseed's governance cases on the real path

**Goal:** Twinseed grades the gateway from its committed state: each operation's governance case and the preview listing, never the agent's response.

### Sub-Issues
- Export governance cases for Twinseed
- Pass Twinseed's six governance cases on the real path

### Exit Criteria
- Twinseed's six governance cases pass against the gateway and Latticevine's real adapter: a lost preview response, a rejection, a changed patch, an expired approval, an interrupted check and an ordinary successful preview.
- Each operation's governance case is exported from committed rows, keyed by operation ID.
- A deliberately duplicated preview from a double fails Twinseed's case even when the receipt looks correct.

---

## Phase 6 — `v1.0.0`: Freeze and release

**Goal:** Anyone with Docker installs Briarhedge from the release and reproduces the four-part demo and the release gate's evidence.

### Sub-Issues
- Test at least 100 combinations against the expectation table
- Measure decision latency apart from reviewer wait
- Freeze the policy input and pin the frozen messages
- Review the security invariants before release
- Publish the image, Compose files and sample policies
- Write the install guide and audit walkthrough
- Tag v1.0.0-rc.1 and v1.0.0

### Exit Criteria
- v1.0.0-rc.1 passes Twinseed's six cases, and no schema or policy input changes between it and v1.0.0.
- At least 100 combinations of scope, capability and evidence freshness match the independent expectation table.
- A clean install from the published Compose files and image digests reproduces the four-part demo through the scripted MCP client.
- Decision latency is published separately from reviewer wait time.

### `v1.0.0` GA Release Checklist
- [ ] Twinseed's six governance cases pass against v1.0.0-rc.1 with Latticevine's real adapter.
- [ ] No schema, policy input or migration changed between v1.0.0-rc.1 and v1.0.0.
- [ ] At least 100 combinations match the independent expectation table.
- [ ] Fifty retry groups of ten concurrent calls produced zero unapproved previews and one preview per approved, dispatched operation.
- [ ] Expiry at the exact deadline, policy replacement during review, OPA unavailability, checker unavailability and lost responses are each tested and pass.
- [ ] Database state is identical before and after a policy simulation.
- [ ] Decision latency is published separately from reviewer wait time.
- [ ] The pinned parcel-desk tag is the frozen one, and its cases file passes.
- [ ] The image digests for amd64 and arm64 and the Compose files are published, and a clean install reproduces the four-part demo.
- [ ] No open bug against a guarantee in docs/PRODUCT.md.
- [ ] SECURITY.md states the trust assumptions and how to report a vulnerability privately.

---

## Post-`v1.0.0` Horizons (Future)
- The extensions' hooks into the trio as minor releases, such as a checker answering checker_response/v1 for another sample application.
- The MCP tasks extension for pending reviews, once the Python SDK implements it.
- Signed policy bundles verified by OPA.
- OAuth access tokens from an authorization server in place of configured bearer tokens.
- A checker runner that isolates each check in its own container.
- Tools beyond the receipt preview, each with its own decision table.
- Upgrading to the MCP revision due in March 2027 once the Python SDK supports it.
