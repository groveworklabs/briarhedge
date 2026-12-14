# `Lendwell` — Roadmap to `v1.0.0`

All work toward General Availability is tracked under the single [**`v1.0.0` GitHub Milestone**](https://github.com/octo/demo/milestone/1), organized into **2 vertical phases** (`v0.1.0` → `v1.0.0`) using GitHub Parent Issues (`epic`) and native Sub-Issues.

Each phase ships runnable, tested, documented software rather than disconnected horizontal layers.

```mermaid
flowchart LR
    M1["v0.1.0 (#1)\nFoundation"] --> M2["v1.0.0 (#4)\nRelease"]
```

---

## Phase 1 — `v0.1.0`: Foundation ([#1](https://github.com/octo/demo/issues/1))

**Goal:** A member can reserve one tool.

### Sub-Issues
- [#2](https://github.com/octo/demo/issues/2) — Scaffold the repository, dev environment and CI
- [#3](https://github.com/octo/demo/issues/3) — Reserve a tool

### Exit Criteria
- A reservation survives a restart.

---

## Phase 2 — `v1.0.0`: Release ([#4](https://github.com/octo/demo/issues/4))

**Goal:** Lendwell is ready for a library to rely on.

### Sub-Issues
- [#5](https://github.com/octo/demo/issues/5) — Publish v1.0.0

### Exit Criteria
- A fresh install follows the published guide without help.

### `v1.0.0` GA Release Checklist
- [ ] No open P0 bugs.

---

## Post-`v1.0.0` Horizons (Future)
- Multi-branch libraries.
