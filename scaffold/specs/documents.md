# Remaining documents

## Purpose

This spec covers the written pieces of Stage 5 that have no spec of their own: the README, the license, the hygiene files, and the places you write in `CONTRIBUTING.md`, `SECURITY.md` and the pull request template. Each marker in those three files names one section below, so you can go straight to the one you need.

## Required content

Each section below says where its piece goes, what it must contain, the bar it must meet, and gives an example for Lendwell, a booking service for community tool libraries. Three rules apply to all of them.

### Where the invariants come from

The invariants you write in three places, the checklist in `CONTRIBUTING.md`, the security invariants in `SECURITY.md` and the checklist in the pull request template, all come from the guarantees in `docs/PRODUCT.md`, and they agree with the numbered invariants in `AGENTS.md`. Keeping one source means a reviewer who ticks the pull request template is checking the product's guarantees, and a change to a guarantee shows where else to change.

### Fixed text and marked places

`render` installs `CONTRIBUTING.md`, `SECURITY.md` and `.github/PULL_REQUEST_TEMPLATE.md` once, with the product's name filled in, and never overwrites them afterwards. Their fixed text must stay as installed: it states the conventions that the `PR Conventions` check and the `Protect main` ruleset enforce, and the readiness check compares it with the template. Do not reword, reorder or tidy it. If a fixed sentence seems wrong for the project, tell the owner instead of editing it. When the owner renames the product, replacing the old name wherever `render` filled it into the fixed text is the one change to fixed text that is allowed: the check compares these files with the template filled in with the manifest's current name, and `render` does not install them again. `specs/brief.md` gives the steps.

Each place marked with a line such as `<!-- scaffold:write documents.md#security-intro -->` must be replaced with written text: delete the marker line and write in its place. Deleting a marker without writing in its place fails the check.

### Atomicity and branch ownership

`CONTRIBUTING.md` already states, in its fixed text, the rules that `AGENTS.md` repeats: one milestone, one epic per phase, sub-issues under epics. Each sub-issue owns one branch, named `<type>/<issue-number>-<short-kebab-summary>`, and no branch carries work for two issues. Each pull request addresses exactly one sub-issue: the pull request that completes it uses `Closes #<number>`, and when a sub-issue needs a second pull request, the earlier one uses `Refs #<number>`. A branch without an issue number is only for a small maintenance or documentation change that has no sub-issue, and its pull request closes no issue. Everything you write here follows these rules, examples included.

Do not link to anything under `scaffold/` from any of these files, because `finish` removes that directory.

## The bar

- Every piece is about this product: no sentence would read true of another project.
- The invariants in all three places come from the guarantees in `docs/PRODUCT.md` and agree with `AGENTS.md`.
- The fixed text of the three installed files is unchanged, apart from the rename exception, and no marker is left.
- Nothing claims a capability, a check or a setting that does not exist yet.

## What the check looks for

- `F-CONTRIBUTING`, `F-SECURITY`, `F-PR-TEMPLATE`: the file exists and keeps all the fixed text of its template, with the product's name filled in.
- `F-MARKERS`: no tracked file outside `scaffold/` contains a marker. The detail names each `path:line`.
- `F-README`, `F-LICENSE` and `F-HYGIENE`: described in their sections below.
- `F-PATHS`: every tracked file is a root markdown file, a license, one of the three hygiene files, or under `docs/`, `.github/` or `scaffold/`, and `.github/workflows/` holds only the four shipped workflows.

## README

**Where it goes.** `README.md` at the root, replacing what is there. If the file begins with `<!-- scaffold:template-readme -->`, it is Scaffold's own README: none of it stays, and that first line is itself a marker. If it was the owner's seed README, its words are already kept in `scaffold/session/brief.md`, so replace it too.

**Required content.**

- The name and the tagline.
- The project's current status, near the top: for example, that it is pre-release and which phase is in progress. Until the scaffold sub-issue lands there is no code, and a reader must not be led to think otherwise.
- Why it exists: the problem it solves, for whom.
- An architecture diagram, such as a Mermaid flowchart, which GitHub renders, with a sentence or two explaining it.
- The core capabilities, labelled as `v1.0.0` scope. Do not present planned capabilities as existing: write them as what `v1.0.0` will do, under a heading that says so.
- The tech stack, as decided in the ADR, with a link to it.
- A documentation index linking to `docs/PRODUCT.md`, `docs/ROADMAP.md`, the ADR, `AGENTS.md`, `CONTRIBUTING.md` and `SECURITY.md`.
- The license: its name and a link to `LICENSE`, or a statement that the project is proprietary.

**The bar.** A newcomer learns what the product is, whether they can use it today, and where to read more. Nothing describes a capability as available before it is. The stack matches the ADR, every link resolves, and the license matches `LICENSE` and the manifest.

**What the check looks for.** `F-README` passes when `README.md` has a heading with content for each section in the table, and no marker.

| Section | Heading keywords |
| :--- | :--- |
| Why it exists | `why`, `problem`, `motivation`, `about` |
| Architecture | `architecture` |
| Capabilities | `capability`, `capabilities`, `features`, `scope` |
| Stack | `stack`, `technology`, `technologies`, `built with` |
| Documentation | `documentation`, `docs` |
| License | `license`, `licence` |

How headings are matched:

- Only headings outside fenced code blocks count.
- When a document has a single level-1 heading, that heading is its title and counts for no section, so the README's `# <name>` title stands for nothing.
- A keyword matches in any letter case, and only as a whole word or phrase: `stack` matches "Tech Stack", but `docs` does not match "Docstrings".
- Each heading counts for at most one required section, so a heading that names two, such as "Architecture and Stack", satisfies only one of them. Give each required section a heading of its own.
- A section counts only if it has content under its heading. Write at least one sentence directly under each required heading, before any subheading.

**Example.** The stack is named by kind to keep this spec neutral; yours names what the ADR chose.

````markdown
# Lendwell

Booking for community tool libraries.

> **Status:** pre-release. `v0.1.0` is in progress, and none of the capabilities below is available yet.

## Why Lendwell?

Community tool libraries lend drills, ladders and sewing machines to their members, and most still run on a spreadsheet and a shared inbox. Popular tools get double-booked, members cannot see what is free, and nobody knows what is overdue. Lendwell gives a library one place for its catalogue, reservations and returns.

## Architecture

```mermaid
flowchart LR
    Member --> Service["Web service"]
    Volunteer --> Service
    Service --> DB[("Relational database")]
```

One web service serves the pages and owns all data. The data model is in `docs/PRODUCT.md`.

## Core Capabilities (`v1.0.0` Scope)

- **Catalogue:** volunteers will list tools with their condition.
- **Reservations:** members will reserve an available tool for a date range, and overlapping reservations will be rejected.
- **Returns:** volunteers will check tools back in and record their condition.

## Tech Stack

One web service with server-rendered pages, and one relational database. The reasons are in [ADR-0001](docs/adr/0001-single-service-relational-database.md).

## Documentation

- [Product specification](docs/PRODUCT.md)
- [Roadmap to `v1.0.0`](docs/ROADMAP.md)
- [Stack decision](docs/adr/0001-single-service-relational-database.md)
- [Agent guide](AGENTS.md)
- [Contributing](CONTRIBUTING.md) and [security policy](SECURITY.md)

## License

MIT. See [LICENSE](LICENSE).
````

## License

**Where it goes.** `LICENSE` at the root.

**Required content.** The full standard text of the license the owner chose in the playback, with the year and the copyright holder filled in where the text has places for them. Take the text from an official source you open, such as the SPDX License List or GitHub's license API (`gh api licenses/<id>`), not from memory: a license with altered wording is a different license. The manifest's `[project]` `license` holds the same license's SPDX identifier, and the README's license section names it.

If the owner declares the project proprietary, set `license = "proprietary"` in the manifest and write no `LICENSE` file; the README then says the project is proprietary. The license is the owner's decision, so never choose one for them.

**The bar.** The text is the license's standard text, unaltered apart from the year and the holder, and the README, the manifest and `LICENSE` name the same license.

**What the check looks for.** `F-LICENSE` passes when `LICENSE` exists and is not empty, or when the manifest's license is `proprietary`.

**Example.** Lendwell is MIT-licensed: the manifest has `license = "MIT"`, the README ends with "MIT. See [LICENSE](LICENSE).", and `LICENSE` holds the MIT text, beginning:

```text
MIT License

Copyright (c) 2026 Lendwell contributors
```

## Hygiene files

**Where they go.** `.editorconfig`, `.gitattributes` and `.gitignore` at the root. Each ships with a base that suits any stack.

**Required content.** Extend the three files for the language and framework the ADR chose, keeping their base lines:

- `.gitignore`: the build output and dependency directories of the chosen language and framework, their caches and local environment files, and the secrets the chosen stack will produce, so that none of them is ever committed;
- `.editorconfig`: settings for the language's file types, matching what its formatter expects;
- `.gitattributes`: line endings for the language's file types, and generated or binary files marked as such.

Add nothing else. Linter, formatter and build configuration belong to the scaffold sub-issue, because the first session writes no code or build files; a new dotfile at the root would also fail `F-PATHS`. These three files record the stack decision without being code.

Lines for the chosen language and framework are allowed now, because the ADR has chosen them. Lines for tools not chosen yet, such as CI tools, editors or deploy tools, wait for the scaffold sub-issue that sets them up. Ignore patterns that protect secrets need not wait at all: if the chosen stack will produce signing keys or credential files, such as a release keystore or a service account's key file, add patterns for them now, even before the tools that make them exist, because a secret committed once stays in the history.

**The bar.** Each added line serves the chosen language and framework, or protects a secret the stack will produce. No line names a tool not chosen yet.

**What the check looks for.** `F-HYGIENE` passes when the three files exist.

**Example.** Lendwell's ADR, in this example, chose a language whose build tool writes to `dist/` and keeps downloaded dependencies in `.deps/`, so `.gitignore` gains:

```text
# Build output and dependencies of the chosen language and framework
/dist/
/.deps/
```

It gains no line for an editor or a deploy tool: those wait for the scaffold sub-issue.

## Contributing branch examples

**Where it goes.** `CONTRIBUTING.md`, section 2, in place of the marker after the note that dependency bots are exempt.

**Required content.** A short list, introduced by the line `**Examples:**`, of four to six branch names for this project's own work, taken from its roadmap: at least one `feat/` and one `fix/` branch with an issue number, the scaffold sub-issue's branch, one branch without an issue number for a small documentation or maintenance change that has no sub-issue, and one `release/` branch for a release sub-issue, with its number. Add a few words after each saying what it is for. You write this in Stage 5, before `apply` has created the issues, so use the numbers `apply` will give them, predicted from the roadmap's order; at Stage 6, once the issues exist, replace each with the real numbers that `docs/ROADMAP.md` links to.

Every example must pass the `PR Conventions` check: lowercase, a prefix from the table above it, then letters, digits, dots, underscores or hyphens, starting with a letter or digit.

**The bar.** Each example is this product's work and follows the branch-ownership rules: an issue number wherever a sub-issue exists, and none on the one branch whose change has no sub-issue.

**Example.**

```markdown
**Examples:**

- `chore/2-scaffold-repository-and-ci`: the scaffold sub-issue
- `feat/3-reserve-a-tool`: the sub-issue "Reserve a tool"
- `fix/14-reject-overlap-on-edited-dates`: a bug fix with its own sub-issue
- `docs/clarify-install-guide`: a documentation change with no sub-issue; its pull request closes no issue
- `release/5-publish-v1.0.0`: the release sub-issue "Publish v1.0.0"
```

## Contributing title examples

**Where it goes.** `CONTRIBUTING.md`, section 3, in place of the marker after the note on enforcement.

**Required content.** A short list, introduced by the line `**Examples:**`, of four to six pull request titles for this project, in the form `<type>(<optional-scope>): <concise imperative summary>`. Use the product's area names as scopes, so titles line up with labels. Include one documentation title and one breaking change marked with `!`. Types come from the allowed list, and a scope uses lowercase letters, digits, dots, underscores or hyphens, because the `PR Conventions` check rejects anything else.

**The bar.** Each title describes a plausible change to this product, in the imperative, and passes the `PR Conventions` check.

**Example.**

```markdown
**Examples:**

- `feat(booking): reserve an available tool for a date range`
- `fix(booking): reject overlapping reservations after an edit`
- `docs: add the product specification and the roadmap to v1.0.0`
- `ci: run the format check and the tests on every pull request`
- `feat(booking)!: require a return date on every reservation`
```

## Contributing invariants

**Where it goes.** `CONTRIBUTING.md`, section 5, in place of the marker after the numbered checklist, continuing its numbering.

**Required content.** One more checklist item for changes that touch application code, with one sub-item per invariant in `AGENTS.md`, each saying what a reviewer checks and naming the invariant's number.

**The bar.** Each sub-item comes from a guarantee in `docs/PRODUCT.md`, matches an invariant in `AGENTS.md`, and can be checked from the diff and its tests.

**Example.**

```markdown
4. **Lendwell invariants** (when the change touches application code):
   - Overlapping reservations are still rejected by the database, not only by application code (`AGENTS.md` invariant 1).
   - A reservation is reported as confirmed only after it is stored (invariant 2).
   - Member contact details are shown only to the volunteers and coordinators of the member's library (invariant 3).
```

## Contributing compatibility

**Where it goes.** `CONTRIBUTING.md`, section 6, in place of the marker after the line announcing the backwards-compatibility guarantees of `v1.0.0`.

**Required content.** The compatibility guarantees from `v1.0.0` on: which surfaces users and integrators depend on stay stable within a major version, such as an API, data formats, configuration, a command-line interface or the upgrade path of stored data; what counts as a breaking change; and that a breaking change waits for the next major version and is marked with `!` in its pull request title. Draw the surfaces from the product model in `docs/PRODUCT.md`: only what someone outside the project relies on needs a guarantee.

**The bar.** Each guarantee names a surface that exists in `v1.0.0` scope, and a reviewer could tell whether a change breaks it.

**Example.**

```markdown
From `v1.0.0`, within each major version:

- **Stored data:** an upgrade never loses tools, members or reservations, and every release can upgrade a database from any earlier release of the same major version.
- **Configuration:** the settings in the installation guide keep their names and meaning.
- **Installation:** the published installation guide keeps working for the latest release.

A change that breaks any of these waits for the next major version and is marked with `!` in its pull request title.
```

## Security intro

**Where it goes.** `SECURITY.md`, in place of the marker under the `# Security Policy` title.

**Required content.** One or two sentences saying what the product holds or does that makes security matter, drawn from `docs/PRODUCT.md`, so a reporter knows what is at stake.

After `apply`, run `scaffold/first-session check`. If it reports a feature as not available on this repository, add a sentence that names the feature and says what covers the gap. On a private repository on the GitHub Free plan, that can be the `Protect main` ruleset, secret scanning with push protection, and code scanning; `CONTRIBUTING.md` points here for any protection GitHub does not offer. Private vulnerability reporting is not available on any private repository; then the fixed text's other route, contacting the maintainer directly, is the only one, so say how to reach the maintainer privately. Ask the owner which contact to give; never invent one.

**The bar.** The intro is specific to this product and states every gap the check reported.

**Example.**

```markdown
Lendwell stores the names and contact details of a library's members and the history of what they borrowed, so a flaw that exposes or alters that data is a security issue.
```

Had Lendwell been a private repository on the GitHub Free plan, the intro would go on, with a contact the owner gave:

```markdown
GitHub does not offer this private repository rulesets, secret scanning, code scanning or private vulnerability reporting. Changes still reach `main` only through pull requests, by the convention in `CONTRIBUTING.md`; the `Secret scan` workflow checks every pull request for committed secrets; reviewers check each pull request against the invariants below in place of code scanning; and you can report a vulnerability privately to security@lendwell.example.
```

## Security invariants

**Where it goes.** `SECURITY.md`, in place of the marker under `## Core Security Invariants in Scope`.

**Required content.** A list of the security-relevant guarantees from `docs/PRODUCT.md`, each written as an invariant a reporter could test: what is protected, from whom, and which component enforces it. Add the invariants that hold for every project: no secrets in the repository, and only synthetic data in tests and fixtures. A way to break any item on this list is a vulnerability in scope.

**The bar.** Each item traces to a guarantee in `docs/PRODUCT.md` or to the ADR, agrees with `AGENTS.md`, and is concrete enough for a reporter to tell whether a finding breaks it.

**Example.**

```markdown
- **Member privacy:** a member's contact details are visible only to the volunteers and coordinators of their own library; every query that returns them filters by the library of the person asking.
- **Booking integrity:** no request, however timed, creates overlapping reservations for one tool; the database rejects them.
- **Secrets:** no credential is committed to the repository; the service reads its secrets from its environment.
- **Synthetic test data:** tests and fixtures never contain a real member's details.
```

## PR template invariants

**Where it goes.** `.github/PULL_REQUEST_TEMPLATE.md`, in place of the marker under `## Project Invariants (check all that apply)`.

**Required content.** A checkbox list: one short box per invariant in `AGENTS.md`, one for no secrets or real personal data in code, fixtures or logs, and a last box for changes that touch no application code.

**The bar.** The boxes cover the same invariants as the `CONTRIBUTING.md` checklist, each short enough to read at a glance and tick from the diff.

**Example.**

```markdown
- [ ] Overlapping reservations are still rejected by the database (invariant 1)
- [ ] A reservation is confirmed only after it is stored (invariant 2)
- [ ] Member contact details stay within the member's library (invariant 3)
- [ ] No secrets or real member data in code, fixtures or logs
- [ ] N/A (docs or chore only)
```

## See also

Optional reading: the versions of these files in `baas.to`, another project. Read them for their shape and depth, not their content: your project's decisions come from your own brief and research, even if its domain is close to yours. Nothing here depends on opening them: [README.md](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/README.md), [LICENSE](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/LICENSE), [.gitignore](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/.gitignore), [CONTRIBUTING.md](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/CONTRIBUTING.md), [SECURITY.md](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/SECURITY.md), [.github/PULL_REQUEST_TEMPLATE.md](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/.github/PULL_REQUEST_TEMPLATE.md).
