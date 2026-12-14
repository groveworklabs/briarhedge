# Agent guide and its entry points

## Purpose

`AGENTS.md` is the one guide every coding agent follows in this repository: the architecture and its boundaries, the invariants that keep the product's guarantees, the discipline of the stack, and the Git workflow. `CLAUDE.md` and `.github/copilot-instructions.md` are entry points that lead to it, so that whichever agent opens the repository works by the same rules.

You write all three in Stage 5, from `docs/PRODUCT.md`, the ADR, the roadmap and the research notes.

## Required content

### AGENTS.md

Keep the banner. `AGENTS.md` starts with a block between `<!-- scaffold:banner -->` and `<!-- scaffold:banner-end -->` saying that the first session is pending. Leave that block exactly as it is, at the top of the file, and write the guide below it. Until the first session ends, any agent that opens the repository has to learn from the banner that the playbook comes first. `finish` removes the banner in the same commit that removes Scaffold, and the check reads the file without it.

Below the banner, write:

1. **A statement that this file is canonical for every agent,** followed by pointers to the other documents: `docs/PRODUCT.md`, `docs/ROADMAP.md`, the ADR under `docs/adr/`, `CONTRIBUTING.md` and `SECURITY.md`. Agents start here, so this is where they learn where everything else is. Do not point to anything under `scaffold/`, because `finish` removes it.
2. **An architecture summary and hard boundaries.** Summarise the components from the ADR and what each owns, then state the boundaries an agent must not cross: which component may read or write which data, and the dependencies the ADR rules out, such as a second runtime or a kind of library it rejected. A boundary is a rule ("only the web service touches the database"), not a description.
3. **Numbered non-negotiable invariants derived from the product guarantees.** Each guarantee in `docs/PRODUCT.md` becomes one or more invariants: the engineering rule that keeps it true. Number them, because `CONTRIBUTING.md`, `SECURITY.md` and the pull request template refer to them. Each invariant says what to do, concretely enough to check in review, and what mistake it prevents.
4. **Stack discipline,** covering:
   - generated files: which they are, and that they are regenerated from their source, never edited by hand;
   - migrations: that a merged migration is never edited, only followed by a new one;
   - runtime hygiene: the rules for resources, timeouts, concurrency and errors that the stack's documentation or the peers' experience calls for;
   - verification before pushing: the commands an agent runs before every push.

   Where the stack has no generated code or no migrations, say so in a line, so nobody has to wonder. Until the scaffold sub-issue lands there are no verification commands to name: say that the scaffold sub-issue of `v0.1.0` establishes them, naming it by its title, and that this section will list them then.
5. **The Git, branch and pull request workflow:**
   - Never push to `main`; every change lands through a pull request, as the `Protect main` ruleset enforces.
   - All work toward `v1.0.0` sits in one milestone, with one epic per phase and the sub-issues under their epics.
   - Each sub-issue owns one branch, named `<type>/<issue-number>-<short-kebab-summary>`. No branch carries work for two issues.
   - Each pull request addresses exactly one sub-issue. The pull request that completes it uses `Closes #<number>`; when a sub-issue needs a second pull request, the earlier one uses `Refs #<number>`.
   - A branch without an issue number is only for a small maintenance or documentation change that has no sub-issue, and its pull request closes no issue.
   - Branch names are lowercase and use a prefix from `CONTRIBUTING.md`; pull request titles follow Conventional Commits with a type from `CONTRIBUTING.md`. The `PR Conventions` check enforces both.
   - Never commit secrets or a real environment file. The secret scan and push protection catch mistakes; they do not replace care.

   One branch per sub-issue keeps each review small and each issue's history in one place, and `Closes` on the completing pull request is what moves the roadmap forward on GitHub.

### CLAUDE.md

`CLAUDE.md` holds the line `@AGENTS.md`, which makes Claude Code load `AGENTS.md`. Keep that line exactly as it is, on a line of its own.

Below it you may add up to five notes that only Claude Code needs, such as which documents to read before a certain kind of change. Do not restate rules from `AGENTS.md`: two copies of a rule drift apart, and `AGENTS.md` is the one that counts. If nothing is specific to Claude Code, the import line alone is right.

`.github/copilot-instructions.md` has its own section below, because its marker points there.

## The bar

- Every line of `AGENTS.md` is a rule an agent can follow or a pointer to one. Description that instructs nobody belongs in `docs/PRODUCT.md` or the ADR.
- Each invariant is concrete enough to check in review, and says what mistake it prevents.
- Each guarantee in `docs/PRODUCT.md` has at least one invariant, and each dependency the ADR rules out appears as a boundary.
- The workflow section agrees with `CONTRIBUTING.md` and with what the `PR Conventions` check enforces.
- `CLAUDE.md` and the Copilot quick reference add nothing that contradicts or replaces `AGENTS.md`.

## What the check looks for

- `F-AGENTS`: `AGENTS.md`, read without its banner, has a heading with content for each section in the table below, and mentions `docs/PRODUCT.md`, `docs/ROADMAP.md`, `docs/adr/`, `CONTRIBUTING.md` and `SECURITY.md`.
- `F-CLAUDE`: `CLAUDE.md` has a line that is exactly `@AGENTS.md`.
- `F-COPILOT`: `.github/copilot-instructions.md` mentions `AGENTS.md` and has at least three non-blank lines.
- `F-MARKERS`: no marker is left in any file outside `scaffold/`, so the marker line in `.github/copilot-instructions.md` must be gone. The banner in `AGENTS.md` is not a marker and stays.

| Section of `AGENTS.md` | Heading keywords |
| :--- | :--- |
| Architecture and boundaries | `architecture`, `boundary`, `boundaries` |
| Invariants | `invariant`, `invariants`, `non-negotiable`, `guarantees` |
| Stack discipline | `discipline`, `codegen`, `hygiene`, `verification`, `engineering`, `conventions` |
| Workflow | `git`, `branch`, `branching`, `pull request` |

How headings are matched:

- Only headings outside fenced code blocks count.
- When a document has a single level-1 heading, that heading is its title and counts for no section. The banner and its heading are removed before matching, so the guide's own title is that heading.
- A keyword matches in any letter case, and only as a whole word or phrase: `git` matches "Git, Branch and Pull Request Workflow", but not "Digital".
- Each heading counts for at most one required section, so a heading that names two, such as "Invariants and Verification", satisfies only one of them. Give each required section a heading of its own.
- A section counts only if it has content under its heading. Write at least one sentence directly under each required heading, before any subheading.

## Example

Lendwell's `AGENTS.md`, below the banner, which stays above it unchanged. It names components by kind to keep this spec neutral; yours names what the ADR chose.

```markdown
# Lendwell — Agent Guide

This file is the canonical guide for every coding agent working on Lendwell. Read these before a structural change:

- Product specification and data model: `docs/PRODUCT.md`
- Roadmap and issue map: `docs/ROADMAP.md`
- Stack decision: `docs/adr/0001-single-service-relational-database.md`
- Branch, commit and pull request conventions: `CONTRIBUTING.md`
- Security invariants: `SECURITY.md`

## 1. Architecture and Hard Boundaries

Lendwell is one web service with server-rendered pages, backed by one relational database.

- Only the web service reads or writes the database.
- Do not add a job runner, a cache, a second runtime or a separate browser application without a new ADR; ADR-0001 rules each out for `v1.0.0`.

## 2. Non-Negotiable Invariants

1. **The database rejects overlaps.** The constraint on reservations that rejects overlapping dates stays; application checks may add to it but never replace it. Prevents a double-booking when two requests race.
2. **Confirmed means stored.** Tell a member a reservation is confirmed only after its transaction commits. Prevents a confirmation for a reservation that a restart loses.
3. **Contact details stay inside the library.** Every query that returns a member's contact details filters by the library of the volunteer or coordinator asking. Prevents one library seeing another's members.

## 3. Stack Discipline

- Every schema change is a new migration, committed with the code that needs it; a merged migration is never edited.
- Nothing in Lendwell is generated, so there are no generated files to protect.
- Every request has a timeout, and every database connection is released on every path, errors included.
- There are no verification commands yet. The sub-issue "Scaffold the repository, dev environment and CI" in `v0.1.0` establishes them, and this section will list them.

## 4. Git, Branch and Pull Request Workflow

- Never push to `main`; every change lands through a pull request.
- Each sub-issue owns one branch, named `<type>/<issue-number>-<short-kebab-summary>`. No branch carries work for two issues.
- Each pull request addresses exactly one sub-issue. The pull request that completes it uses `Closes #<number>`; when a sub-issue needs a second pull request, the earlier one uses `Refs #<number>`.
- A branch without an issue number is only for a small maintenance or documentation change with no sub-issue; its pull request closes no issue.
- Pull request titles follow Conventional Commits, with the types listed in `CONTRIBUTING.md`.
- Never commit secrets or a real environment file.
```

Lendwell's `CLAUDE.md`:

```markdown
@AGENTS.md

## Claude Code notes

- Before changing the data model, read the data model in `docs/PRODUCT.md` and invariants 1 and 2 in `AGENTS.md`.
```

## Copilot quick reference

`.github/copilot-instructions.md` begins with a line telling Copilot to follow `AGENTS.md`. Keep that line: it is what makes `AGENTS.md` canonical for Copilot too. Replace the marker line under it, `<!-- scaffold:write agents.md#copilot-quick-reference -->`, with a short quick reference: a heading such as `## Quick reference` and a handful of bullets.

Copilot may read only this file, so it needs the essentials at hand, while `AGENTS.md` stays the full and canonical version. The quick reference contains:

- where the product specification, the roadmap and the ADR are;
- the stack and its hard boundaries, in a line;
- the invariants by number, a few words each, with `AGENTS.md` named as the place for the full rules;
- the branch name format and the pull request title format;
- how a pull request links its sub-issue: `Closes #<number>` from the pull request that completes it, `Refs #<number>` from an earlier one;
- the verification commands, or which sub-issue establishes them.

Everything in it agrees with `AGENTS.md`, and nothing appears only here: a rule found only in the quick reference would bind Copilot and no other agent. The check needs the file to mention `AGENTS.md` and to have at least three non-blank lines, and the marker to be gone.

Example, Lendwell's `.github/copilot-instructions.md`:

```markdown
Follow `AGENTS.md` at the repository root. It is the canonical guide for every coding agent in this repository.

## Quick reference

- Product specification: `docs/PRODUCT.md`; roadmap: `docs/ROADMAP.md`; stack decision: `docs/adr/0001-single-service-relational-database.md`.
- One web service and one relational database; no job runner, cache or second runtime without a new ADR.
- Invariants, in full in `AGENTS.md`: 1. the database rejects overlapping reservations; 2. confirmed means stored; 3. contact details stay inside the library.
- Branches: `<type>/<issue-number>-<short-kebab-summary>`. Pull request titles: Conventional Commits.
- Each pull request addresses one sub-issue: `Closes #<number>` from the one that completes it, `Refs #<number>` from an earlier one.
- Verification commands: none yet; the scaffold sub-issue of `v0.1.0` establishes them.
```

## See also

Optional reading: `baas.to`'s agent guide and its two entry points, another project's versions of these files. Read them for their shape and depth, not their content: your project's decisions come from your own brief and research, even if its domain is close to yours. Nothing here depends on opening them: [AGENTS.md](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/AGENTS.md), [CLAUDE.md](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/CLAUDE.md), [.github/copilot-instructions.md](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/.github/copilot-instructions.md).
