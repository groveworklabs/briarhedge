# Roadmap and its manifest

## Purpose

The roadmap takes the product from nothing to `v1.0.0` in phases that each ship working software. You write it as a manifest, `scaffold/session/manifest.toml`. The tool renders `docs/ROADMAP.md` from it and creates the GitHub milestone, epics and sub-issues from the same file, so the document and the issues cannot disagree.

You write it in Stage 4, after Gate 1, from `docs/PRODUCT.md`, the ADR and the research notes.

## Required content

### Phases

- One `v1.0.0` milestone holds all the work. You write its description; the tool creates it.
- Phases run from `v0.1.0` to `v1.0.0`, with as many in between as the product needs, numbered `v0.2.0`, `v0.3.0` and so on. Each phase becomes one epic on GitHub, titled `[v0.N.0] <phase name>`.
- Each phase is a vertical slice: it ships runnable, tested, documented software that does something a user can see, rather than one horizontal layer such as "the data layer". A slice brings integration problems to light in the phase that causes them, and leaves something to demonstrate at the end of every phase.
- Each phase has a goal, one sentence in terms of what a user can do; its sub-issues; and exit criteria that can be observed or tested. "The catalogue works" is not an exit criterion; "a volunteer adds a tool and a member finds it by name" is.
- The final phase, `v1.0.0`, covers production readiness and release, for example the installation and upgrade guide, backups, and a review of the security invariants, and then the release itself. It carries the release checklist: what must hold on the day you tag `v1.0.0`.
- Post-`v1.0.0` horizons list what comes after general availability: the later items of the product model and the extensions the peers offer. They tell a contributor which ideas are deferred rather than rejected.

Every guarantee in `docs/PRODUCT.md` is established by some phase before `v1.0.0`.

### Sub-issues

Every sub-issue has:

- an imperative title, such as "Reserve a tool" rather than "Reservations";
- a scope of one or two sentences;
- acceptance criteria as a checkable list, each item something a reviewer can confirm is true or false;
- at least one area;
- exactly one epic: it sits under the phase that lists it;
- a size of one or two focused pull requests. Split larger work into several sub-issues: each sub-issue owns one branch, and a long-lived branch collects conflicts and diffs too large to review.

### The scaffold sub-issue

The first sub-issue of `v0.1.0` is always the code scaffold and CI, with the key `scaffold` and the area `devops`. The first session writes no code, so this sub-issue is where the chosen stack becomes real. Its acceptance criteria come from ten named fields in `[phases.issues.gates]`, one for each thing the scaffold must establish, so that none can be left out. Write each one as a criterion for the chosen stack, naming the actual tools from your research. Each must commit the project to:

- `layout`: a repository layout with an entry point that builds and runs.
- `dev_environment`: one command that starts a local development environment, and task-runner targets for lint, format, test and build.
- `ci`: CI on pull requests and on `main` that runs a format check, lint or static analysis, the tests in the stack's strictest practical mode, and a build.
- `dependency_audit`: a dependency vulnerability audit, and Dependabot extended to the stack's package ecosystems.
- `code_scanning`: CodeQL extended to the stack's languages, or a documented alternative where CodeQL does not support them.
- `generated_code`: a drift check for any generated code or specifications. If the stack generates nothing, say so and why; the field cannot be empty, so the decision stays visible.
- `workflow_hardening`: workflows with least-privilege permissions, actions pinned to commit SHAs, and superseded runs cancelled.
- `required_checks`: the new CI checks added to the required checks of the `Protect main` ruleset.
- `agent_docs`: `AGENTS.md` and `CONTRIBUTING.md` updated with the real verification commands.
- `secrets`: an example environment file, and no committed secrets.

The tool lists the ten gates, in this order, as the scaffold issue's acceptance criteria, followed by any `acceptance` items you give it.

### The manifest

The manifest is a TOML file with the tables below. Every key not listed here is reported as unknown, which catches misspellings.

`[project]`, once:

| Key | Meaning |
| :--- | :--- |
| `name` | The product's name. It titles `docs/ROADMAP.md` and fills in the templates. |
| `tagline` | One line saying what the product is. |
| `license` | The license's SPDX identifier, such as `MIT`, or `proprietary` when the owner declares the project proprietary; then no `LICENSE` file is needed. |
| `required_approvals` | How many approving reviews the `Protect main` ruleset requires, from 0 to 10. Optional, with 0 as the default, which is right for a solo maintainer, who cannot approve their own pull requests. |

`[milestone]`, once:

| Key | Meaning |
| :--- | :--- |
| `description` | One paragraph for the `v1.0.0` milestone: what general availability means, from the confirmed playback. |

`[[areas]]`, once per product area:

| Key | Meaning |
| :--- | :--- |
| `name` | Lowercase letters, digits and hyphens, starting with a letter. It becomes the label `area:<name>`. |
| `description` | The label's description, also shown in the area list of the bug report template. |

An area named `devops` always exists; it holds CI, tooling and releases.

`[[phases]]`, once per phase, in order:

| Key | Meaning |
| :--- | :--- |
| `version` | `vMAJOR.MINOR.PATCH`. |
| `name` | The phase's name; its epic is titled `[<version>] <name>`. |
| `goal` | One sentence. |
| `areas` | The areas the phase touches; its epic gets their labels and the `epic` label. |
| `exit_criteria` | A list of statements that can be observed or tested. |

`[[phases.issues]]`, once per sub-issue, under the phase it belongs to:

| Key | Meaning |
| :--- | :--- |
| `key` | A stable identifier of lowercase letters, digits and hyphens, starting with a letter. The lock file maps each key to its issue number, so do not change a key once `apply` has run. |
| `title` | The issue's title, in the imperative. |
| `areas` | The issue's areas; it gets their labels. |
| `scope` | One or two sentences. |
| `acceptance` | A list of checkable criteria. |

`[phases.issues.gates]`, only under the scaffold issue: the ten keys above, each a string.

`[release]`, once:

| Key | Meaning |
| :--- | :--- |
| `checklist` | The release checklist of the `v1.0.0` phase, as a list. |

`[horizons]`, once:

| Key | Meaning |
| :--- | :--- |
| `items` | The post-`v1.0.0` horizons, as a list. |

Order matters in TOML. Write a phase's own keys before its first `[[phases.issues]]`. Each `[[phases.issues]]` belongs to the `[[phases]]` above it, and `[phases.issues.gates]` belongs to the issue above it, so put the gates straight after the scaffold issue's own keys and before the next `[[phases.issues]]`.

### Validation

`plan` and `render` validate the manifest and report every problem at once, each as `<location>: <problem>`, for example `phases[0].issues[1].areas: unknown area 'billing'`. The rules:

- `[project]`: `name`, `tagline` and `license` are non-empty strings; `required_approvals`, if present, is an integer from 0 to 10.
- `[milestone]`: `description` is a non-empty string.
- `[[areas]]`: there is at least one; each `name` matches `^[a-z][a-z0-9-]*$` and is unique; each `description` is a non-empty string; an area named `devops` exists.
- `[[phases]]`: there are at least two; each `version` matches `vMAJOR.MINOR.PATCH`; versions strictly increase; the first is `v0.1.0` and the last is `v1.0.0`; `name` and `goal` are non-empty strings; `exit_criteria`, `areas` and the phase's issues are not empty; `areas` names only defined areas.
- `[[phases.issues]]`: `key` matches `^[a-z][a-z0-9-]*$` and is unique across the manifest; `title` is non-empty, at most 256 characters, and unique; `areas` is not empty and names only defined areas; `scope` is a non-empty string; `acceptance` is not empty, except on the scaffold issue, whose gates stand in for it.
- The scaffold issue: the first issue of the first phase has the key `scaffold`, its areas include `devops`, and it has `[phases.issues.gates]` with exactly the ten keys, each a non-empty string. No other issue has gates.
- `[release]` `checklist` and `[horizons]` `items` are not empty.
- Every item of every list is a non-empty string, and an unknown key anywhere is a problem.

A file that is not valid TOML is reported as a single problem, because nothing after the syntax error can be read.

### Preview, then Gate 2

1. Run `scaffold/first-session render`. It validates the manifest and writes `docs/ROADMAP.md` from it. Before `apply` there are no issue numbers, so the preview has no issue links; it gets them when you run `render` again after `apply`. `render` also writes `.github/CODEOWNERS` and the rendered issue templates, and installs `CONTRIBUTING.md`, `SECURITY.md` and `.github/PULL_REQUEST_TEMPLATE.md` where they do not exist yet; you write their marked places in Stage 5.
2. Run `scaffold/first-session plan`. It prints one line for each thing `apply` would create or change on GitHub: the labels, the milestone, each epic and sub-issue, the sub-issue links, the ruleset, and the merge and security settings. It changes nothing on GitHub.
3. Commit and push the manifest and the preview, then present Gate 2 to the owner:
   - the phases, each with its goal, sub-issues and exit criteria, or a pointer to the pushed `docs/ROADMAP.md`;
   - what `apply` will do, counted from the output of `plan`: how many issues (epics and sub-issues), how many labels, the milestone, the ruleset, and which repository settings change;
   - that approving also authorises `apply` to create the issues and change the repository's settings, and that issues cannot be deleted through the API, so issues created from a wrong roadmap stay for the owner to close by hand.
4. Then stop until the owner approves. If they ask for changes, edit the manifest, run `render` and `plan` again, and present what changed. When the owner approves, record their words exactly as they gave them, then commit and push:

```
scaffold/first-session record gate 2 --text "<the owner's words>"
```

`apply` refuses to run without this record. The record is your statement of what the owner said, so record only an approval they actually gave, in their words.

Never edit `docs/ROADMAP.md` by hand: change the manifest and run `render`. If the roadmap changes after `apply`, take the change to the owner first, then run `plan` and `apply` again. `apply` updates titles, bodies and labels and adds new issues; it never closes or deletes anything, and lists any issue whose entry you removed so the owner can close it. Run `render` afterwards so `docs/ROADMAP.md` matches.

## The bar

- Every phase is a vertical slice that ends in runnable, tested, documented software, and its exit criteria can be observed or tested.
- The phases follow the product model in `docs/PRODUCT.md`, and each of its guarantees is established before `v1.0.0`.
- The scaffold sub-issue's ten gates name the chosen stack's real tools, as found in the research.
- Every sub-issue meets the sub-issue rules, and none needs more than two focused pull requests.
- The final phase carries a release checklist that could be ticked on release day.
- The horizons hold what the product model defers.
- `scaffold/first-session plan` exits 0.

## What the check looks for

No headings are matched in the roadmap: `docs/ROADMAP.md` must be exactly what `render` writes, and GitHub must match the manifest.

- `F-ROADMAP`: the lock records the milestone and every phase and issue of the manifest, which means `apply` has created them, and `docs/ROADMAP.md` is exactly what `render` writes from the manifest and the lock. Run `render` after `apply` so the issue links are in.
- `G-LABELS`, `G-MILESTONE`, `G-EPICS`, `G-SUB-ISSUES`: on GitHub, every label the manifest calls for exists with its description; the `v1.0.0` milestone has the manifest's description; each epic and sub-issue has the title, body, milestone and labels the manifest calls for; and each sub-issue is linked under its epic. An issue edited by hand on GitHub fails the check until `apply` restores it.
- `G-SCAFFOLD-ISSUE`: the scaffold sub-issue is linked under the `v0.1.0` epic.
- `P-GATE-2`: the owner's approval of Gate 2 is recorded.

## Example

Lendwell's manifest, complete and valid. It is deliberately small: a real roadmap has phases between `v0.1.0` and `v1.0.0`, several sub-issues in each, and scaffold gates that name the stack's actual tools.

```toml
[project]
name = "Lendwell"
tagline = "Booking for community tool libraries."
license = "MIT"
required_approvals = 0

[milestone]
description = "General availability of Lendwell."

[[areas]]
name = "devops"
description = "CI, tooling and releases"

[[areas]]
name = "booking"
description = "Catalogue, reservations and returns"

[[phases]]
version = "v0.1.0"
name = "Foundation"
goal = "A member can reserve one tool."
areas = ["devops", "booking"]
exit_criteria = ["A reservation survives a restart."]

[[phases.issues]]
key = "scaffold"
title = "Scaffold the repository, dev environment and CI"
areas = ["devops"]
scope = "Lay out the project and its pipeline."

[phases.issues.gates]
layout = "The service builds and starts from a documented entry point."
dev_environment = "One command starts a local environment; lint, format, test and build targets exist."
ci = "CI runs a format check, lint, tests and a build on every PR and on main."
dependency_audit = "Dependencies are audited in CI and Dependabot covers the package ecosystem."
code_scanning = "CodeQL analyses the project's language."
generated_code = "Not applicable: nothing is generated."
workflow_hardening = "Workflows use least-privilege permissions and SHA-pinned actions."
required_checks = "The new CI checks are required by Protect main."
agent_docs = "AGENTS.md and CONTRIBUTING.md name the real verification commands."
secrets = "An example environment file exists and no secret is committed."

[[phases.issues]]
key = "reserve"
title = "Reserve a tool"
areas = ["booking"]
scope = "A member reserves an available tool for a date range."
acceptance = ["A reservation for an available tool succeeds.", "An overlapping reservation is rejected."]

[[phases]]
version = "v1.0.0"
name = "Release"
goal = "Lendwell is ready for a library to rely on."
areas = ["devops"]
exit_criteria = ["A fresh install follows the published guide without help."]

[[phases.issues]]
key = "release"
title = "Publish v1.0.0"
areas = ["devops"]
scope = "Tag and publish the release."
acceptance = ["The v1.0.0 release is published."]

[release]
checklist = ["No open P0 bugs."]

[horizons]
items = ["Multi-branch libraries."]
```

On a repository with no issues or pull requests yet, `apply` creates the issues in roadmap order: the `[v0.1.0] Foundation` epic is #1, the scaffold sub-issue #2, "Reserve a tool" #3, the `[v1.0.0] Release` epic #4 and "Publish v1.0.0" #5.

## See also

Optional reading: `baas.to`'s roadmap, whose layout the rendered `docs/ROADMAP.md` follows. Nothing here depends on opening it: [docs/ROADMAP.md](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/docs/ROADMAP.md).
