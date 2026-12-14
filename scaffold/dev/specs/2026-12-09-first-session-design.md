# Scaffold: first-session design

- **Date:** 2026-12-09
- **Status:** Approved by the owner on 2026-12-09. Refined while planning and while building; see the notes at the end of section 12. It is the current reference for the template.
- **Reference project:** `edward-sf/baas.to` at `ac417d8` (docs PR #30 is `a86c41f`)

## 1. Intent

Scaffold is a template repository. A repository created from it (an *instance*) starts life with a process that an AI coding agent follows in its first session. That session turns a brief idea into a project that is ready for feature work:

- a tech stack chosen by comparing the idea against real projects in the same domain,
- a phased roadmap to `v1.0.0`,
- canonical product, contributor, security and agent documentation,
- a protected, security-scanned GitHub repository whose milestone, epics and sub-issues mirror the roadmap.

**Why.** `baas.to` began as a ten-line README proposing Python, FastAPI, Celery and Supabase. Before any code was written, research into five production peers replaced that stack with Go, River and provider-agnostic Postgres, and ADR-0001 recorded the reasoning. One docs PR and the GitHub setup around it then gave every later change a clear direction. Scaffold makes that start repeatable, so real work always begins from a well-founded direction and best practice is a given rather than something the owner has to ask for.

## 2. Terms

| Term | Meaning |
| :--- | :--- |
| Owner | The person who created the instance and owns its decisions. |
| Agent | Any AI coding agent working in the instance. Scaffold does not assume a particular one. |
| Instance | A repository created from Scaffold with "Use this template". |
| Brief | Whatever the owner provides to start: a short seed README, or a prompt such as "I want to make a habit tracking app" or "I want to make a project using Rust". |
| First session | The work from brief to merged docs PR. It may span several agent sessions; it is one piece of work. |
| Deliverable | One thing the first session must produce, listed in section 6. |
| Gate | A point where the agent stops until the owner approves. |

## 3. Goals, non-goals and anti-goals

**Goals**

1. From a brief of any size, reach the state `baas.to` was in after PR #30 and its GitHub setup.
2. Choose the stack by domain-peer research and record it in ADR-0001. A stack proposed in the brief is a hypothesis to test unless the owner says it is fixed.
3. Make the expectations of the first session explicit, and check them mechanically wherever a machine can.
4. Apply `baas.to` conventions: branch naming, Conventional Commit PR titles, one `v1.0.0` milestone, one epic per `v0.N.0` phase, native sub-issues, a protected `main`.
5. Turn on security scanning and repository protection without being asked.
6. Work with any agent that can read markdown, run a command and call the GitHub REST API.
7. Leave no trace of Scaffold in the instance once the first session ends.

**Non-goals**

- No stack-specific content in the template: no language CI, linter configuration, build files, container files or code.
- No code scaffold in the first session. Repository layout, dev environment and language CI are the first sub-issue of `v0.1.0`.
- No project-management tooling after the first session. Once it ends, GitHub issues and `docs/ROADMAP.md` are maintained by hand, as in `baas.to`.
- No packaging as Claude Code skills or as a generator CLI.
- Conventions from the `Standards` and `AgentOps` repositories are out of scope.

**Anti-goals** (outcomes that make this a failure even if it runs)

- An agent accepts the brief's stack without confronting it with peers.
- Template boilerplate, placeholders or Scaffold files survive in the instance.
- GitHub issues and `docs/ROADMAP.md` disagree.
- A check passes for something it could not verify.
- Setup works only with an admin token, or only in one agent harness.
- The first session writes product code.

## 4. Constraints

1. **Templates copy files only.** "Use this template" copies the default branch's files. Labels, milestones, issues, rulesets and security settings are not copied, so the process must create them in every instance.
2. **What an agent can reach varies, step by step.** In the Claude Code cloud session used to write this design:
   - before the Claude GitHub App was installed on the repository, pushes were refused and merge and security settings could not be read;
   - after it was installed, those settings could be read, but the Dependabot alert endpoints were still refused, by the session's proxy rather than by GitHub;
   - the token GitHub gives a workflow has no administration rights at all.

   So any single step may be refused for the agent, and every such step needs a path the owner can run.
3. **An agent's credential may not be allowed to change workflow files.** GitHub requires a separate permission for commits that touch `.github/workflows/`.
4. **GitHub features vary by visibility and plan.** Code scanning and native secret scanning are free on public repositories and paid on private ones.
5. **REST only.** Some agent environments block GitHub GraphQL. The tool uses REST endpoints exclusively.
6. **Sessions are ephemeral.** Working state is committed and pushed so another session can resume.
7. **Harness-assigned branches.** Some harnesses pin the agent to a branch name that breaks the naming convention, and may refuse pushes to any other branch.
8. **Template workflows also run in Scaffold itself**, because they live in its `.github/workflows/`.
9. **The agent's knowledge may be stale.** Peer facts, GitHub API behavior and pinned versions are checked against live sources during the work, not recalled. `docs.github.com` was unreachable from the session that wrote this design, so GitHub API behavior is confirmed by calling the API.

## 5. Approaches

| | Approach | Trade-off |
| :--- | :--- | :--- |
| A | **Playbook only.** One markdown playbook; the agent writes every doc and makes every GitHub call by hand, then ticks a checklist. | Smallest to build. Setup is not repeatable, results vary by run, and expectations rest on the agent following prose. |
| B | **Playbook, deliverable specs, setup tool and readiness check.** Described in the rest of this document. | Expectations are enforced and setup is repeatable, at the cost of a tool to build, test and maintain. |
| C | **Claude Code skills.** The same process packaged as skills with subagents. | Best orchestration, but Claude-only, whereas `baas.to` makes `AGENTS.md` canonical for every agent. |

Also considered and dropped: a cookiecutter-style generator, which cannot research or exercise judgment, and a GitHub Action that runs an agent when the repository is created, which cannot ask the owner anything.

**The owner chose B.** It enforces the expectations with a check instead of trust, and it gives the owner a way to run the steps an agent's token cannot. C can be layered on B later without changing it.

## 6. What the first session delivers

This list is the contract. Each item gets a stable ID in `scaffold/DELIVERABLES.md`, and the readiness check reports against the same IDs. The two gate approvals are checked alongside them.

### 6.1 In the repository

| Deliverable | Path | Produced by |
| :--- | :--- | :--- |
| Product README | `README.md` | Agent, to spec |
| License | `LICENSE` | Agent, from the owner's choice (omitted only if the owner declares the project proprietary) |
| Product specification | `docs/PRODUCT.md` | Agent, to spec |
| Stack decision | `docs/adr/0001-<slug>.md` | Agent, to spec, after peer research |
| Roadmap to `v1.0.0` | `docs/ROADMAP.md` | Rendered by the tool from the roadmap manifest |
| Agent guide | `AGENTS.md` | Agent, to spec |
| Claude Code entry point | `CLAUDE.md` | Imports `@AGENTS.md`, plus a few Claude-specific notes |
| Copilot entry point | `.github/copilot-instructions.md` | Points to `AGENTS.md`, plus a short quick reference |
| Contributing guide | `CONTRIBUTING.md` | Fixed convention text, plus project sections written to spec |
| Security policy | `SECURITY.md` | Fixed reporting text, plus project invariants written to spec |
| Code owners | `.github/CODEOWNERS` | Rendered by the tool from the repository owner |
| Issue templates | `.github/ISSUE_TEMPLATE/` | Feature request shipped verbatim; bug report and `config.yml` rendered by the tool with the product's areas and URLs |
| PR template | `.github/PULL_REQUEST_TEMPLATE.md` | Fixed sections, plus the project's invariant checklist |
| PR conventions check | `.github/workflows/pr-conventions.yml` | Shipped verbatim; same rules as `baas.to` |
| Secret scan | `.github/workflows/secret-scan.yml` | Shipped verbatim |
| CodeQL | `.github/workflows/codeql.yml` | Shipped verbatim, analysing workflow files; the project's languages are added by the scaffold sub-issue |
| Dependabot | `.github/dependabot.yml` | Shipped verbatim for GitHub Actions; other ecosystems are added by the scaffold sub-issue |
| Repository hygiene | `.editorconfig`, `.gitattributes`, `.gitignore` | Base shipped; the agent extends them for the chosen stack |

### 6.2 On GitHub

| Deliverable | Detail |
| :--- | :--- |
| Labels | `epic`, plus one `area:<name>` label per product area with a description. `area:devops` always exists. |
| Milestone | A single `v1.0.0` milestone with a one-paragraph description. |
| Epics | One parent issue per phase, titled `[v0.N.0] <Phase name>`, labelled `epic` and its areas, in the milestone. Body: Goal, Exit Criteria, pointer to the roadmap and ADR. |
| Sub-issues | Linked natively under their epic, in the milestone, with at least one area label. Body: Scope, Acceptance Criteria. Sized for one or two focused PRs. |
| Scaffold sub-issue | The first sub-issue of `v0.1.0` is always the code scaffold and CI. Its required content is in section 8.3. |
| `Protect main` ruleset | Pull request required; linear history; force pushes and deletions blocked; review threads resolved before merge; required status checks on an up-to-date branch, starting with the PR conventions check and the secret scan. |
| Merge settings | Squash merge using the PR title as the commit subject; merge commits disabled; head branches deleted on merge. |
| Security features | Secret scanning with push protection, Dependabot alerts and security updates, and private vulnerability reporting, wherever GitHub makes them available to the repository. |
| Docs PR | One PR from a conforming `docs/` branch with a Conventional Commit title, carrying everything in 6.1 and the first-session report. |

### 6.3 What the docs PR must not contain

- Source code, build or package manifests, container files, task-runner files or language CI.
- Any file outside root markdown files, `LICENSE`, the three hygiene dotfiles, `docs/` and `.github/`.
- Any Scaffold marker, placeholder or file.

## 7. The process

The playbook (`scaffold/PLAYBOOK.md`) is short. It is an index of stage cards, and each card names its inputs, the one spec to read, its output and its exit condition. An agent reads a spec when it reaches that stage, not before.

```
Brief ─▶ Research ─▶ Direction ─▶ GATE 1 ─▶ Roadmap ─▶ GATE 2 ─▶ Docs ─▶ GitHub setup ─▶ Docs PR ─▶ Finish
                      PRODUCT.md   owner     manifest   owner                                        owner
                      ADR-0001     approves  + preview  approves                                     merges
```

### Stage 0: Start

The instance's root `AGENTS.md` says the first session has not happened and points to the playbook. The agent runs the tool's `init`, which:

- refuses to run in the template repository itself,
- checks the prerequisites: `gh` is authenticated, the agent can push to the repository, issues are enabled, and the default branch is `main`. Anything missing is reported with its fix before any other work starts. A `GH_REPO` that names another repository than a GitHub `origin` is refused, naming both,
- removes the files that exist only for developing Scaffold (section 10),
- records the repository's owner, name, visibility and default branch,
- tells the owner of a private repository which features the GitHub Free plan offers only to public repositories (rulesets, secret scanning and push protection, code scanning), and that the first session records any GitHub declines as not available (section 9.3).

### Stage 1: Brief

The agent captures the brief verbatim, then asks only what the brief leaves open and what would change the product or the stack. A seed README needs few questions; a one-line prompt needs more. The stage ends when the owner confirms a playback containing:

- **Product statement:** what it is, who it is for, why it should exist and what makes it distinct.
- **What `v1.0.0` means:** what must be true for the owner to call it generally available.
- **Constraints, sorted into fixed and open.** A technology named as the point of the project ("a project using Rust") is fixed. A technology listed as a proposal (the `baas.to` seed's Python stack) is open. Where the brief does not make this clear, the agent asks.
- **Distribution and license,** and whether anyone besides the owner will review PRs.
- **Non-goals** the owner already knows.

If the brief contains no product idea, the agent helps the owner reach one by proposing a few directions that fit the stated constraint. It does not pick one silently.

### Stage 2: Domain-peer research

The agent finds three to six production-grade projects in the product's domain, preferring open source because the stack and architecture can be inspected. For each peer it records what the project is, its stack, the architectural decisions that bear on this product's core requirement, and any operational lessons the project has published.

It then synthesises:

- where the peers converge,
- where the brief's proposed stack diverges, and whether the divergence is justified for this product,
- which guarantees the peers treat as non-negotiable in this domain,
- what the peers treat as core and what they treat as an extension.

Every claim about a peer carries a link to a source the agent opened in this session. If the agent has no web access, it stops and tells the owner. The owner may waive the requirement, in which case the ADR states that the research was unverified.

Once a stack is emerging, the agent also identifies that stack's standard quality gates: formatter, linter, type checking, test runner and its strict modes, dependency audit, static analysis and generated-code checks. These feed the scaffold sub-issue and `AGENTS.md`. They are named in documents, not installed.

### Stage 3: Direction, then Gate 1

The agent writes `docs/PRODUCT.md` and `docs/adr/0001-<slug>.md` to their specs.

Before the owner sees them, the ADR gets a **challenge pass**: an adversarial read by a fresh agent where the harness can dispatch one, otherwise by the same agent re-reading as a critic. The pass works from a fixed list of review questions in the ADR spec. The agent folds the findings in and records in the ADR what the pass changed.

**Gate 1.** The agent presents the direction: the recommended stack, what changed from the brief and why, the alternatives, and the open risks. Nothing later is written until the owner approves. The owner's approval is recorded verbatim in the session state.

### Stage 4: Roadmap, then Gate 2

The agent writes the roadmap as a manifest (section 9.1), then runs `render` for a preview of `docs/ROADMAP.md` and `plan` for a list of everything `apply` would create or change on GitHub.

**Gate 2.** The owner approves the roadmap. This approval is also the authorisation to create issues and change repository settings, because issues cannot be deleted through the API. It is recorded verbatim, and `apply` refuses to run without it. The record is the agent's statement of what the owner said. It is a speed bump and an audit trail, not proof.

### Stage 5: Remaining documents

The agent writes the README, `AGENTS.md` and its two entry points, `CONTRIBUTING.md`, `SECURITY.md`, the license and the project sections of the templates, and extends the hygiene files for the chosen stack. These are reviewed in the docs PR and need no gate of their own.

### Stage 6: GitHub setup

`apply` creates the labels, milestone, epics and sub-issues, links the sub-issues, applies the ruleset and merge settings, and enables the security features. It is idempotent and can be re-run after a partial failure.

Where a step is refused for lack of rights, `apply` carries on with the rest and then prints, for the owner, the exact `gh api` commands and the equivalent steps in the GitHub settings pages. The ruleset ships as a JSON file that the settings page can import. After `apply`, `render` writes `docs/ROADMAP.md` again with real issue links.

Issues are created before the PR is opened, so the first epic is issue #1, as in `baas.to`.

### Stage 7: Docs PR

The agent pushes a `docs/` branch and opens one PR with a Conventional Commit title. The naming rule is as strict as in `baas.to`: only Dependabot and Renovate branches are exempt.

If the harness has assigned a branch name that breaks the convention, the agent asks the owner for permission to push a conforming branch. If the harness still refuses the push, the agent keeps pushing to its own branch. The owner creates `docs/first-session` at the agent's head commit, with the command the agent gives and the check prints, and opens the PR from it; the agent records that PR's number. After each later push the PR needs, the agent gives the owner the command that moves `docs/first-session` forward to its new head commit: `gh api -X PATCH repos/<owner>/<repo>/git/refs/heads/docs/first-session -f sha=<head>`, without `force`, so GitHub refuses any update that is not a fast-forward and nothing on the branch can be overwritten. This includes `finish`'s two commits, one command each, the first first. The second deletes a workflow file, so the owner's credential needs permission to write workflows; otherwise the owner deletes `.github/workflows/first-session.yml` on `docs/first-session` themselves. Until the PR's head branch conforms, the check reports the PR item as failing. The agent never weakens the check. A later session resuming the work asks for the same permission to continue on the docs branch, and if its harness pins it too, starts its own branch from the head of the earlier session's branch, so that every update stays a fast-forward.

The agent opens the PR with a draft body and records its number, then sets the full body. It follows the PR template and adds the first-session report: the readiness check's output, any steps still waiting on the owner, both recorded approvals, and anything unavailable on this repository.

### Stage 8: Finish

When the owner is satisfied with the PR, the agent runs `finish`. It refuses unless, at the current commit, no item fails and every unverified item has been confirmed by the owner (section 9.3). It then removes `scaffold/` and the first-session banner in one commit and the first-session workflow in a second, and the agent updates the report in the PR body.

If the agent's credential cannot push a commit that deletes a workflow file, the agent drops that second commit with the one git command `finish` prints, and the owner deletes the file on the branch.

The owner merges. The agent never approves or merges the PR. Feature work begins with the scaffold sub-issue on its own branch.

### What the owner sees

```
You:    I want to make a habit tracking app.
Agent:  [3 or 4 questions, one at a time: who it is for, what v1.0.0 means, fixed constraints, license]
Agent:  Here is the brief as I understand it. Confirm or correct.
Agent:  I compared five habit and routine trackers. Direction for approval:
        stack, what changed from your brief and why, alternatives, risks.      <- Gate 1
You:    Approved.
Agent:  Roadmap preview: 5 phases, 19 sub-issues. This will create 24 issues,
        8 labels, 1 milestone and 1 ruleset. Approve to proceed.               <- Gate 2
You:    Approved.
Agent:  PR #25 is open. Readiness: 29 passed, 0 failed, 2 I cannot verify.
        Two steps need you, because they were refused for me: [commands]
You:    Done, both are on.
Agent:  29 verified, 2 confirmed by you. Scaffold is removed.
        The PR is ready for you to merge.
```

## 8. Deliverable specs

Each written deliverable has a spec in `scaffold/specs/` giving its required content and the bar it must meet. The agent writes to the spec. It does not fill in a skeleton.

Every spec stands alone. Where an example helps, the spec carries a short original one from a neutral domain, so that an agent does not imitate the specifics of a financial product. `baas.to` is public, and the specs link to its documents at a pinned commit as supporting material, but no spec depends on the agent being able to open those links.

### 8.1 `docs/PRODUCT.md`

**Required content:** name and one-sentence positioning; problem statement as concrete pains; target users and what each needs; product model, meaning what `v1.0.0` includes and what comes later; the few non-negotiable guarantees; system architecture and data model, with a diagram where it helps; explicit non-goals for `v1.0.0`.

**Bar:** nothing in it would read true of a different product. Every guarantee is testable. The non-goals name things a reader would otherwise assume are in scope. The guarantees are the source for the invariants in `AGENTS.md`, the scope section of `SECURITY.md` and the checklist in the PR template.

### 8.2 `docs/adr/0001-<slug>.md`

**Required content:**

- Status, date and decision makers.
- Context: what the brief proposed, the fixed and open constraints, the peers reviewed as a table with links, and the problems found in the brief's proposal, if any.
- Decision: the stack by component, each with its reason.
- Alternatives considered, always including the brief's own proposal, with the reason each was not chosen.
- Consequences: positive, then trade-offs with mitigations.
- Review notes: what the challenge pass changed, or what it tested if it changed nothing.

**Bar:** every choice traces to a product requirement or to peer evidence. A constraint the owner fixed is recorded as the owner's constraint, not justified after the fact. Trade-offs are stated honestly.

**Challenge-pass questions** (the starting list; the spec may add to it): Does any component force two runtimes or concurrency models to coexist? Is there a point where two systems must both be written for one operation to be durable? Does the stack add infrastructure that the peers manage without? Does it tie the product to one vendor? Can the target user operate it? Does any single entity carry requirements that contradict each other? What does the stack make hard that the roadmap needs?

### 8.3 Roadmap

**Required content:**

- One `v1.0.0` milestone.
- Phases from `v0.1.0` to `v1.0.0`, as many as the product needs. Each is a vertical slice that ships runnable, tested, documented software, with a goal, sub-issues and exit criteria that can be observed or tested.
- The final phase covers production readiness and release, and carries a release checklist.
- Post-`v1.0.0` horizons.

**Sub-issue rules:** an imperative title; a scope of one or two sentences; acceptance criteria as a checkable list; at least one area; exactly one epic; sized for one or two focused PRs.

**The scaffold sub-issue** is always first in `v0.1.0`. Its acceptance criteria, adapted to the chosen stack, must cover the following. The manifest has one named field for each, so none can be left out:

- repository layout with an entry point that builds and runs;
- a one-command local dev environment and task-runner targets for lint, format, test and build;
- CI on PRs and `main` running a format check, lint or static analysis, tests in the stack's strictest practical mode, and a build;
- a dependency vulnerability audit, and Dependabot extended to the stack's ecosystems;
- CodeQL extended to the stack's languages, or a documented alternative where CodeQL does not support them;
- drift checks for any generated code or specifications;
- workflows with least-privilege permissions, actions pinned to commit SHAs, and cancelled superseded runs;
- the new checks added to the `Protect main` required checks;
- `AGENTS.md` and `CONTRIBUTING.md` updated with the real verification commands;
- an example environment file, and no committed secrets.

### 8.4 `AGENTS.md`

**Required content:** a statement that it is canonical for every agent, with pointers to the other docs; an architecture summary and hard boundaries, including forbidden dependencies from the ADR; numbered non-negotiable invariants derived from the product guarantees; stack discipline covering generated files, migrations, runtime hygiene and verification before pushing; and the Git, branch and PR workflow.

Until the scaffold sub-issue lands there are no verification commands to name, so the section says which sub-issue establishes them.

**Bar:** every line is a rule an agent can follow or a pointer to one. Each invariant is concrete enough to check in review and says what mistake it prevents.

### 8.5 Other documents

- **`README.md`:** name and tagline, why it exists, an architecture diagram, core capabilities labelled as `v1.0.0` scope, the tech stack, a documentation index and the license. It states the project's current status and does not present planned capabilities as existing.
- **`CONTRIBUTING.md`:** the convention sections ship as fixed text, because they must match what the PR conventions check and the ruleset enforce. They cover branch protection, branch naming, commits and PR titles, the issue and milestone workflow, and versioning. The branch-protection section claims the `Protect main` ruleset only where GitHub offers rulesets to the repository and points to `SECURITY.md` for any protection it does not offer. The agent writes the examples, the invariant checklist and the compatibility guarantees for `v1.0.0`.
- **`SECURITY.md`:** supported versions, private reporting and what to include ship as fixed text. The agent writes the security introduction, which states every feature the check reports as not available and what covers the gap, and the security invariants in scope.
- **Fixed text and the rename exception.** `render` installs `CONTRIBUTING.md`, `SECURITY.md` and the PR template once, with the product's name filled in, and the check compares their fixed text with the template filled in with the manifest's current name. The agent never edits fixed text, with one exception: when the owner renames the product, the agent replaces the old name wherever `render` filled it into the fixed text of `CONTRIBUTING.md` and `SECURITY.md`, so that the check passes again. After `finish`, renaming is an ordinary edit.
- **Atomicity and branch ownership,** stated in `CONTRIBUTING.md` and `AGENTS.md`: one milestone, one epic per phase, sub-issues under epics. Each sub-issue owns one branch named `<type>/<issue>-<slug>`. No branch carries work for two issues. Each PR addresses exactly one sub-issue: the PR that completes it uses `Closes #<number>`, and when a sub-issue needs a second PR, the earlier one uses `Refs #<number>`. A branch without an issue number is only for small maintenance or documentation changes that have no sub-issue; its PR closes no issue.

### 8.6 Markers

Fixed-text files mark the parts the agent must write with a `scaffold:` comment naming the spec section. The readiness check fails while any such marker remains, so unfinished work can always be found with one search. The first-session banner in `AGENTS.md` is marked the same way but stays until the end: `finish` removes it and aborts if any marker is left afterwards.

## 9. The tool

One command-line tool lives in `scaffold/`. It is Python 3.11 or later using only the standard library, and it reaches GitHub by running `gh api`. This works in agent containers, on GitHub runners and on the owner's machine, with whatever authentication `gh` already has. The tool checks its prerequisites first and says plainly what is missing.

### 9.1 Roadmap manifest

A TOML file in the session state, written by the agent and holding:

- project identity: name, tagline, license, required approvals (default 0, for a solo maintainer);
- product areas, each with a name and description;
- the milestone description;
- phases, each with a version, name, goal, exit criteria and sub-issues;
- sub-issues, each with a key, title, areas, scope and acceptance criteria;
- the release checklist and post-`v1.0.0` horizons.

`docs/ROADMAP.md` and the GitHub issues are both produced from this one file, so they agree by construction. A lock file records the issue number assigned to each key.

### 9.2 Commands

| Command | Behavior |
| :--- | :--- |
| `init` | Stage 0, as described in section 7. |
| `plan` | Validates the manifest and prints, after the repository's `owner/name`, everything `apply` would create or change. Writes nothing to GitHub; it writes the resolved ruleset to the session state, for the owner to import. |
| `apply` | Prints the repository's `owner/name` first, then makes the changes in section 6.2. Idempotent: it finds existing objects through the lock file, falling back to an exact title match within the milestone. After a manifest edit it updates titles, bodies and labels and adds new issues. It links each sub-issue the lock owns with `replace_parent: true`, as GitHub's REST reference documents for adding a sub-issue, so a sub-issue moved to another phase moves to its new epic. A settings write GitHub declines because the repository's plan does not offer the feature is recorded as not available (section 9.3), not handed to the owner. It never closes or deletes anything; removed entries are listed for the owner to close. Refuses without a recorded Gate 2 approval. |
| `render` | Writes `docs/ROADMAP.md`, `CODEOWNERS` and the rendered parts of the issue templates. |
| `check` | The readiness check. Also the way to see progress and resume. |
| `record` | Stores a gate approval, an owner confirmation, GitHub's answer that a feature is not available (`record unavailable`, section 9.3) or the docs PR number in the session state. |
| `finish` | Stage 8, as described in section 7. |

The tool never merges, approves, force-pushes, closes or deletes.

### 9.3 Readiness check

`check` evaluates every deliverable in section 6 and reports each as one of:

| Result | Meaning |
| :--- | :--- |
| Pass | Verified. |
| Fail | Missing or wrong. |
| Not available | GitHub does not offer the feature to this repository: private vulnerability reporting on a private repository, or, on a private repository on the GitHub Free plan, the `Protect main` ruleset, secret scanning with push protection, and code scanning. The reason is shown, and the gap is recorded in `SECURITY.md`. |
| Unverified | The credential in use could not read the setting. The owner is named as the one who must confirm it. |
| Confirmed by owner | An unverified repository setting the owner has confirmed. The owner's words are recorded verbatim against the item's ID in the session state, in the same way as the gate approvals. |

An unverified item is never counted as a pass, and a confirmed item is always reported as confirmed, not as verified.

**What can be confirmed.** Only the seven repository settings can: `G-RULESET`, `G-MERGE-SETTINGS`, `G-SECRET-SCANNING`, `G-PUSH-PROTECTION`, `G-DEPENDABOT-ALERTS`, `G-DEPENDABOT-UPDATES` and `G-VULN-REPORTING`, and only while the check cannot read them. Every other item must be read, and one the check cannot read stays unverified until it can.

**What is not available.** A feature is not available only when GitHub says so; a refusal of the credential in use is not that answer. GitHub declining a feature because of the repository's plan, such as a ruleset write on a private repository answered with 403 or 422 and a message about upgrading or making the repository public, is recorded as not available with GitHub's message, never handed to the owner as a refusal and never confirmed. `apply` records the answers it gets itself. Where the agent's credential is refused and the owner, running the step, gets GitHub's answer, the agent records the owner's quote of it with `record unavailable <ID> --text "<GitHub's message>"`, which takes only the seven settings items and `F-CODEQL`, and only on a private repository. `apply` keeps such a record while its own write for the item is refused, and replaces it once it settles the item. An item recorded as not available reads so only while the feature is absent, off or unreadable: a ruleset or merge setting that is there and readable but set up wrong fails, because GitHub does offer it.

- `check` exits non-zero if any item fails.
- `finish` is stricter: it also refuses while any item is unverified and unconfirmed.

The check runs in two places: locally, by the agent or the owner; and as a workflow on the docs PR, so the owner has evidence that does not depend on the agent's account of its own work. The workflow's token cannot read administration settings, so its run verifies the files, the issues and whatever else it can read, fails only on failures, and lists the rest as unverified. The workflow is not a required status check, because it is removed by `finish` and a required check that no longer exists would block every later PR.

What it checks:

- **Files:** every deliverable in 6.1 exists; required sections are present and not empty; no markers remain; no file sits outside the paths allowed by 6.3.
- **Consistency:** every phase and sub-issue in the manifest exists on GitHub with the right title, labels, milestone and parent; links in `docs/ROADMAP.md` resolve to those issues; the scaffold sub-issue is first in `v0.1.0`.
- **Protection and security:** the ruleset is active on the default branch with the required rules; merge settings and security features are as specified, as far as the token can read them.
- **The PR:** the branch name and title conform, and it targets the default branch.

Structure checks tolerate wording. They confirm that each required section exists and has content, not that a heading matches a fixed string, so a product can name its sections in its own terms as `baas.to` does.

## 10. Template layout and lifecycle

```
/
├── README.md                     Scaffold's own README; replaced by the product's
├── AGENTS.md                     "First session pending": points to the playbook
├── CLAUDE.md                     @AGENTS.md
├── .editorconfig  .gitattributes  .gitignore
├── .github/
│   ├── copilot-instructions.md   Points to AGENTS.md
│   ├── dependabot.yml
│   ├── ISSUE_TEMPLATE/feature_request.yml
│   └── workflows/
│       ├── pr-conventions.yml    kept
│       ├── secret-scan.yml       kept
│       ├── codeql.yml            kept
│       └── first-session.yml     readiness check, and the tool's own tests; removed by finish
└── scaffold/                     removed by finish
    ├── PLAYBOOK.md
    ├── DELIVERABLES.md
    ├── specs/                    one per written deliverable
    ├── templates/                fixed-text files with markers, rendered files, and the ruleset JSON
    ├── <the tool>
    ├── session/                  brief, research notes, manifest, lock, recorded approvals
    └── dev/                      Scaffold's own design docs, plans and tests; removed by init
```

**Three lifetimes:**

1. **Kept for the life of the project:** everything in section 6.1.
2. **First session only:** `scaffold/` and `first-session.yml`. They are removed by `finish` in the last commit of the docs PR, so they leave `main` when that PR merges.
3. **Template development only:** `scaffold/dev/`. Removed by `init`, so an agent running a first session never reads Scaffold's own design documents.

Files that need project values, such as `CODEOWNERS`, live in `scaffold/templates/` until rendered, so the template repository itself never shows broken files. Files that are the same for every project sit at their final paths from the start.

**Workflows in the template itself.** The PR conventions check, secret scan and CodeQL run in Scaffold too, so Scaffold follows its own conventions. `first-session.yml` holds two jobs: the readiness check, which runs only where the repository is not a template, and the tool's tests, which run only where it is. Keeping both in one file means the first session changes a workflow file exactly once, in the `finish` commit. The workflow runs on pull requests to `main` only, cancelling a superseded run. Each job's guard reads the documented `github.event.pull_request.base.repo.is_template` field of the pull request event: the readiness job runs where it is false, and not for Dependabot's pull requests; the tests run where it is true. `main` is protected, so every change reaches it through a pull request, and the tests do not run again after a merge.

**Resuming.** The session state is committed and pushed on the docs branch. A new session reads the banner in `AGENTS.md`, runs `check` and continues from the first stage whose deliverables are not yet passing.

**Scaffold's own development docs** live in `scaffold/dev/`, not in `docs/`, because the root `docs/` directory of the template becomes the product's `docs/` directory in every instance.

## 11. Verifying Scaffold itself

1. **Tool tests,** run by the template-only job in `first-session.yml` against a fake GitHub with no network access. They cover manifest validation, `plan` output, `apply` idempotency and resumption after partial failure, refused steps producing owner instructions, `render` against a golden file, each `check` result for each deliverable, and `finish` refusing on a failing or unconfirmed item and removing exactly the right files. A further test asserts that the IDs in `DELIVERABLES.md` and the IDs the check reports are the same set.
2. **Rehearsal with the `baas.to` seed.** A fresh agent runs the playbook against the August seed README in a scratch copy, with GitHub writes in dry-run. It passes if the research confronts the Python, Celery and Supabase proposal with peer evidence and the file deliverables pass `check`. It does not have to choose Go.
3. **Rehearsal with a one-line prompt,** "I want to make a habit tracking app", to exercise the brief stage.
4. **Live rehearsal** in a throwaway repository created from the template, exercising real issue creation, sub-issue linking, the ruleset and the owner fallback for refused steps. This creates a repository, so it runs only when the owner asks for it.

## 12. Decisions

**Decided by the owner**

- `baas.to` conventions; `Standards` and `AgentOps` are ignored.
- The template carries nothing stack-specific. It is a process plus clear expectations.
- The first session stops at the docs PR and GitHub setup, with security scanning on. Code scaffold and language CI are the first sub-issue of `v0.1.0`.
- A brief may be a short README or a one-line prompt.
- Domain-peer research is how the stack is chosen.
- Approach B.

**My calls, for the owner to correct**

1. Gate 1 covers `PRODUCT.md` and ADR-0001 together; Gate 2 covers the roadmap and authorises GitHub changes.
2. A challenge pass on the ADR happens before Gate 1.
3. Atomicity means one or two PRs per sub-issue and one sub-issue per PR; only the PR that completes a sub-issue closes it. Branch ownership means one branch per sub-issue and no branch shared between issues.
4. The roadmap is written as a manifest, and `docs/ROADMAP.md` is rendered from it.
5. The tool is Python 3.11+ standard library plus `gh`, with a TOML manifest.
6. Scaffold removes itself in the last commit of the docs PR, so the readiness workflow is evidence rather than a required check.
7. Required approvals default to 0, as a solo maintainer cannot approve their own PR.
8. CodeQL ships as a workflow analysing workflow files, not through GitHub's default setup, because a workflow needs no admin rights and can be reviewed.
9. Secret scanning in CI uses gitleaks, as `baas.to` does, installed as a pinned, checksum-verified binary so that it also works in organisation-owned repositories.
10. Actions are pinned to commit SHAs. `baas.to` pins to major version tags.
11. The branch naming rule stays as strict as in `baas.to`. When a harness assigns a non-conforming branch, the agent asks for permission to push a conforming one, and the owner creates it if the harness still refuses.
12. The first session may extend `.gitignore` and `.editorconfig` for the chosen stack, as `baas.to` PR #30 did. These record the decision without being code.
13. `SECURITY.md` keeps the 48-hour acknowledgment from `baas.to` as its default wording.
14. Scaffold's own PRs follow the same branch and title conventions.
15. An item the agent cannot verify blocks `finish` until the owner confirms it, and is reported as confirmed by the owner, never as verified.
16. The readiness check and the tool's own tests share one workflow file, so the first session changes a workflow file only once.
17. Specs stand alone, with short original examples. `baas.to` links are supporting material.

**Left to the builder**

- The tool's internal structure and the exact wording of the playbook and specs, provided they carry the content above.
- How structure checks recognise a required section.
- Which settings each kind of credential can read or write, found by probing the API, and therefore which checks can return Unverified.
- Whether the agent's credential can push workflow changes, found by trying while building Scaffold.
- Whether CodeQL results can be made a merge requirement in the ruleset without blocking PRs; if not, CodeQL stays advisory and the docs say so.
- Pinned action SHAs and the scanner version, looked up when building.
- Label colours, and the test framework within the standard library.
- Verification, by calling the API or running a workflow, of: the `is_template` field in workflow event data, the REST sub-issue endpoints, ruleset import, and CodeQL's support for workflow files.

**Refined while planning.** The implementation plan (`scaffold/dev/plans/2026-12-09-first-session.md`) lists nine refinements, and the sections above already reflect them: the banner's exemption from the marker check, the `record` command, which files are rendered from templates, the named scaffold gates, the two-commit `finish`, the `main` prerequisite, the checked gate approvals, CodeQL's scope in the template, and CodeQL staying advisory during the first session.

**Refined while building.** Rulings made while building and reviewing the template changed some details, and the sections above now record them: the owner-created `docs/first-session` branch with fast-forward-only updates (section 7, Stage 7), the rename exception to fixed text (8.5), `replace_parent` when linking (9.2), confirmations limited to the seven settings items and `record unavailable` for what GitHub does not offer (9.2, 9.3), and the first-session workflow running on pull requests only, guarded by `pull_request.base.repo.is_template` (10). Where the implementation plan differs, this design is the current reference.

## 13. Observed on `edward-sf/Scaffold`, 2026-12-09

A read-only probe with the Claude GitHub App installed, recorded here because it grounds constraint 2:

- The repository is public and already marked as a template.
- Secret scanning and push protection are enabled. Dependabot security updates and private vulnerability reporting are off.
- No ruleset applies to `main`. Merge commits and rebase merges are allowed, head branches are not deleted on merge, and the squash commit title is not set to the PR title.
- Readable by the agent: merge settings, security settings, rulesets, the code-scanning setup. Refused by the session's proxy: the Dependabot alert and security-update endpoints.
