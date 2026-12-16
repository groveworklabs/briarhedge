# Contributing & DevOps Conventions

Welcome to `Briarhedge`! This document establishes the repository workflow, branch naming, commit conventions, and branch protection standards used to take `Briarhedge` cleanly to `v1.0.0` and beyond.

---

## 1. Branch Protection (`main`)

Where GitHub offers rulesets to this repository, the `main` branch is protected by an active GitHub Repository Ruleset (**Protect main**) and these settings; `SECURITY.md` lists any protection GitHub does not offer it:

- **Pull Requests required:** Direct pushes to `main` are blocked; every change lands via a PR.
- **Linear history enforced:** Merge commits are disabled; **Squash & Merge** is the default (using the PR title as the commit subject), with Rebase & Merge available when multi-commit history is intentional.
- **Force pushes & deletions blocked:** `main` cannot be force-pushed or deleted.
- **Required status checks:** `PR Conventions`, `Secret scan`, `Lint`, `Test (Python 3.12)`, `Test (Python 3.15)`, `Policy test`, `Build` and `Audit`. A CI job is renamed only in step with the ruleset. CodeQL runs on every pull request and reports to the Security tab; it is not a required check.
- **Conversation resolution:** All PR review threads must be resolved prior to merge.
- **Auto-delete head branches:** Merged PR branches are deleted automatically on GitHub.

---

## 2. Branch Naming Convention

All feature and maintenance branches must follow:

```text
<type>/<issue-number>-<short-kebab-summary>
```

For small maintenance or documentation changes that have no sub-issue, and only for those, `<issue-number>-` is omitted:

```text
<type>/<short-kebab-summary>
```

A pull request from such a branch closes no issue.

### Allowed Prefixes (`<type>`)

| Prefix | Purpose |
| :--- | :--- |
| `feat/` | New user-facing feature or capability |
| `fix/` | Bug fix |
| `docs/` | Documentation-only changes |
| `chore/` | Tooling, dependencies, repo hygiene |
| `refactor/` | Code restructuring without behavior change |
| `test/` | Adding or improving tests / fixtures |
| `ci/` | GitHub Actions and automation workflows |
| `perf/` | Performance and throughput improvements |
| `security/` | Security fixes and hardening |
| `release/` | Release preparation branches |

> Automated dependency bots (`dependabot/*`, `renovate/*`) are automatically exempted by CI.

**Examples:**

- `chore/2-scaffold-repository-and-ci`: the scaffold sub-issue
- `feat/11-dispatch-an-approved-preview`: the sub-issue "Dispatch an approved preview in one transaction"
- `fix/20-block-when-opa-returns-no-result`: a fix under the sub-issue "Block on policy, checker and database failures"
- `docs/explain-the-one-person-confirmation`: a documentation change with no sub-issue; its pull request closes no issue
- `release/40-tag-v1.0.0`: the release sub-issue "Tag v1.0.0-rc.1 and v1.0.0"

---

## 3. Commit Messages & PR Titles (Conventional Commits)

PR titles and squash commit messages must follow [Conventional Commits](https://www.conventionalcommits.org/):

```text
<type>(<optional-scope>): <concise imperative summary>
```

Allowed types: `feat`, `fix`, `docs`, `chore`, `refactor`, `test`, `ci`, `perf`, `security`, `build`, `revert`.
Use `!` before `:` (e.g., `feat(api)!: ...`) for breaking changes.

> **Enforced automatically:** The `PR Conventions` GitHub Actions workflow validates both the branch name and PR title on every pull request.

**Examples:**

- `feat(gateway): hold publish_preview for review`
- `fix(evidence): deny an unrecognised checker verdict`
- `feat(policy): compare two policy bundles over the corpus`
- `docs: add the product specification and the roadmap to v1.0.0`
- `feat(policy)!: require version 2 of the policy input`

---

## 4. Issue & Milestone Workflow

All pre-GA work is tracked under the single **`v1.0.0`** GitHub Milestone:

- **`[v0.N.0]` Parent Issues (`epic`):** Track each vertical release phase and its exit criteria.
- **Sub-Issues:** Linked natively under their parent phase issue.
- **Linking PRs:** The pull request that completes a sub-issue uses `Closes #<number>` in its description, so merging it closes the sub-issue and updates its parent's progress; when a sub-issue needs a second pull request, the earlier one uses `Refs #<number>`.

Each sub-issue is sized for one or two focused pull requests. Each sub-issue owns one branch, named `<type>/<issue-number>-<short-kebab-summary>`. No branch carries work for two issues. Each pull request addresses exactly one sub-issue. The pull request that completes it uses `Closes #<number>`; when a sub-issue needs a second pull request, the earlier one uses `Refs #<number>`.

---

## 5. Pull Request Checklist

Before requesting review or merging a PR, verify:

1. Branch name and PR title pass the `PR Conventions` check.
2. PR links its one sub-issue with `Closes #N`, or `Refs #N` if a later PR will complete it.
3. Tests cover both happy paths and failure/edge cases, and `make lint`, `make test`, `make policy-test`, `make build` and `make audit` pass (see section 7).

4. **Briarhedge invariants** (when the change touches application code, policy or configuration):
   - Any failed, missing or out-of-range answer from OPA blocks the action and is recorded as an operational error, with the reported bundle revision (`AGENTS.md` invariant 1).
   - A preview is written only after a fresh checker pass whose digests equal the approval's, checked in Python as well as in policy; nothing caches a checker or OPA answer (invariant 2).
   - Dispatch compares every field of the action record, the policy revision and the expiry, on PostgreSQL's clock (invariant 3).
   - The dispatch keeps its order: completed and rejected operations answered first, the checker run with no connection held, then one transaction that locks the operation and inserts the preview (invariant 4).
   - The unique constraints and the one-open-review index stay, and a retry of a completed operation writes nothing (invariant 5).
   - The principal comes only from the verified token, and no tool parameter carries a digest, verdict, diff, path or identity (invariant 6).
   - Agent and reviewer credentials, routes and database roles stay separate, and the review page keeps its CSRF, cookie, host and script protections (invariant 7).
   - Code from the checkout runs only in the checker runner, which holds no credential and reaches only the gateway (invariant 8).
   - Rego reads only `input` and bundle data, within the capabilities file (invariant 9).
   - Replay opens no database or gateway connection (invariant 10).
   - Logs and exports are written from committed rows through allowlisted fields, with no patch text, test output, receipt contents or credentials (invariant 11).
   - Credentials appear in configuration only as hashes (invariant 12).

---

## 6. Versioning & Releases

`Briarhedge` follows [Semantic Versioning 2.0.0](https://semver.org/):

- `v0.1.0` – `v0.N.0`: Vertical pre-GA phases leading to feature completion, as planned in `docs/ROADMAP.md`.
- `v1.0.0-rc.1`: Feature-complete release candidate for final testing and sign-off.
- `v1.0.0`: General Availability release with the backwards-compatibility guarantees below.

From `v1.0.0`, within each major version:

- **MCP tools:** `read_receipt`, `check_patch` and `publish_preview` keep their names, their parameters and the meaning of their answers, which follow the `parcel-desk` message versions the release pins.
- **Configuration:** the settings in the install guide keep their names and meaning.
- **Stored data:** every release upgrades a database from any earlier release of the same major version, and pending reviews and approvals survive the upgrade.
- **Policy input:** a policy written against the release's policy input version keeps evaluating the same way; a new input version is added beside it, never in its place.
- **Outputs:** the decision log, the preview listing and the governance case export keep their fields, and the shared messages change only by a new version marker in `parcel-desk`.
- **Commands:** the replay and export commands keep their options and report formats.

A change that breaks any of these waits for the next major version and is marked with `!` in its pull request title.

---

## 7. Development Commands

The host needs [uv](https://docs.astral.sh/uv/) and Docker; Docker runs PostgreSQL, OPA and Regal. Copy `.env.example` to `.env` and set its password once.

| Command | What it does |
| :--- | :--- |
| `make setup` | Installs the locked dependencies into `.venv`, and Playwright's headless Chromium into `.playwright/` (`make browsers`). |
| `make browsers` | Installs Playwright's headless Chromium into `.playwright/`, inside the repository; CI also installs its system libraries. |
| `make lint` | Checks the lock file, ruff formatting and lint, mypy (strict), the workflows with zizmor, and the Rego with `opa fmt`, `opa check --strict` and Regal. |
| `make format` | Rewrites Python and Rego in place. |
| `make test` | Starts PostgreSQL and OPA from the Compose test profile on loopback, clones the pinned `parcel-desk` tag (`make parcel-desk`), installs the browser (`make browsers`), runs pytest, the review page's Playwright test among it, and that tag's schema test, then `alembic upgrade head` and `alembic check`. |
| `make parcel-desk` | Clones the pinned `parcel-desk` tag into `.parcel-desk/` and fails unless it is at the pinned commit with no local changes. |
| `make policy-test` | Generates one `opa test` case per row of the expectation table that OPA decides, then runs them and the policy's own tests with `--fail-on-empty` and a coverage threshold of 100%. |
| `make build` | Builds the policy bundle, inside the OPA image, and the Briarhedge image. |
| `make audit` | Runs pip-audit over `uv export --locked`. |
| `docker compose up` | Runs PostgreSQL (its data in a volume), OPA, the checker runner, the gateway on `127.0.0.1:8400` and the review service on `127.0.0.1:8401`, after `credentials` and `setup` make the credentials, migrate and write the configuration. |
| `make demo` | Runs the scripted demo on a fresh database, then prints the decision log. |
| `make restarts` | Starts the stack, then restarts every service under open reviews and checks that they survive and that a review expiring meanwhile stays void. CI runs it after the demo. |
| `make reviewer-password`, `make agent-token` | Print this stack's reviewer password and agent token, from their volume. |

CI runs the same `make` targets on every pull request.
