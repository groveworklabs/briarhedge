# The docs pull request

## Purpose

One pull request carries everything the first session wrote, from a `docs/` branch with a Conventional Commit title. Its body gives the owner what they need to review and merge it: what it establishes, the readiness check's report, the recorded approvals, and what still waits on them.

## Required content

### When to open it

Open it in Stage 7, after `apply` and the second `render`, so that the issues exist, `docs/ROADMAP.md` links to them, and the first epic is issue #1. Before you open it, commit and push everything, and run `scaffold/first-session check`: no `F-` item fails. One may be not available, as `F-CODEQL` is where code scanning is not.

### The branch

The head branch is `docs/` followed by lowercase letters, digits, dots, underscores or hyphens, starting with a letter or digit: `docs/first-session` is a good name. It has no issue number, because the docs pull request addresses no sub-issue and closes no issue.

This follows the project's rule for branches and issues. Each sub-issue owns one branch named `<type>/<issue-number>-<short-kebab-summary>`, and no branch carries work for two issues. Each pull request addresses exactly one sub-issue: the pull request that completes it uses `Closes #<number>`, and when a sub-issue needs a second pull request, the earlier one uses `Refs #<number>`. A branch without an issue number is only for a small maintenance or documentation change that has no sub-issue, and its pull request closes no issue. The docs pull request is such a change.

The rule is strict for a reason. The `PR Conventions` check tests the branch name of every pull request, and the readiness check's `G-PR` item requires a `docs/` branch; only Dependabot and Renovate branches are exempt from the convention.

### The title

A Conventional Commit title of type `docs`: `docs(<optional-scope>): <concise imperative summary>`, with an optional scope of lowercase letters, digits, dots, underscores or hyphens. For example: `docs: establish the product spec, stack decision and roadmap`.

### When the harness assigned a branch that does not conform

Some harnesses pin you to a branch name such as `claude/<random words>`, and may refuse pushes to any other branch. Then:

1. Ask the owner for permission to push a conforming branch, such as `docs/first-session`, and say why: the conventions check and the readiness check both fail on any other name.
2. If they allow it and the push succeeds, open the pull request from that branch.
3. If the harness still refuses the push, push to the branch you were given, and give the owner the command that creates the conforming branch at your head commit, which `git rev-parse HEAD` prints:

   ```
   gh api -X POST repos/<owner>/<repo>/git/refs -f ref=refs/heads/docs/first-session -f sha=<head commit>
   ```

   Ask them to open the pull request from `docs/first-session`. If a pull request from the non-conforming branch is already recorded, `scaffold/first-session check` prints the same command, with the commit filled in, as the detail of `G-PR`.

   When the owner has opened it, record that pull request's number with `scaffold/first-session record pr <number>`, so that `G-PR` checks the pull request from `docs/first-session` and not an earlier one, then commit and push the session state. If you opened a pull request from your own branch before, ask the owner to close it: two open pull requests for the same work split the review, and you never close one yourself.
4. From then on, keep committing and pushing to the branch your harness allows. Your pushes do not reach `docs/first-session`, so after each push the pull request needs, give the owner the command that moves the docs branch forward to your new head commit. This includes both commits that `finish` makes:

   ```
   gh api -X PATCH repos/<owner>/<repo>/git/refs/heads/docs/first-session -f sha=<your new head commit>
   ```

   Tell the owner that the update is fast-forward only: without `force`, GitHub refuses any update that is not a fast-forward, so the command cannot overwrite anything on the branch. The pull request stays open from `docs/first-session` and picks up each update. Leave out `force` yourself too, because a forced update could throw away commits.

   The owner's credential needs permission to write repository contents, and also workflow files when the update includes `finish`'s second commit, which deletes `.github/workflows/first-session.yml`. Give the owner one command for each of `finish`'s commits, the first commit's command first, so that the first commit still lands if the second update is refused. Once both commits exist, the first is `HEAD~1` and the second is `HEAD`: `git rev-parse HEAD~1` and `git rev-parse HEAD` print their SHAs.

   If GitHub refuses that second update, ask the owner to delete `.github/workflows/first-session.yml` on `docs/first-session` themselves: on GitHub, open the file on that branch, delete it, and commit the deletion directly to `docs/first-session` with the message `ci: remove first-session workflow`. If it is your own push of the second commit that is refused, because your credential may not change workflow files, drop that commit with `git reset --hard HEAD~1 && git push`, give the owner the command for the first commit only, which is now `HEAD`, and ask them to delete the file in the same way.

Until the pull request's head branch conforms, `G-PR` fails. Never weaken, skip or edit a check or a workflow to get past it: the conventions it enforces are the ones every later pull request must follow. A later session that resumes the work asks the owner for the same permission before it continues on the docs branch. If its harness pins it to a branch of its own, it starts that branch, before committing anything, from the head of the earlier session's branch: `docs/first-session`, or the earlier session's own branch when that session was pinned too. That branch may hold commits `docs/first-session` does not have yet, and it descends from `docs/first-session`, so starting from it keeps every later update a fast-forward; starting anywhere else makes GitHub refuse the fast-forward update:

```
git fetch origin <the earlier session's branch>
git checkout -B <your branch> FETCH_HEAD
```

Never force-push, to any branch: a forced update could throw away commits the pull request needs.

### Opening and recording it

Open the pull request against `main` with your harness's own tool for pull requests, or through the REST API, since some environments block GitHub's GraphQL API. Open it with a draft body, such as the summary alone, written to a file outside the repository, so it is never committed:

```
gh api -X POST repos/<owner>/<repo>/pulls -f title="<title>" -f head=docs/first-session -f base=main -F body=@<body file>
```

Record its number, then commit and push the session state:

```
scaffold/first-session record pr <number>
```

Then write the full body, as the next section describes, in the same file, and set it:

```
gh api -X PATCH repos/<owner>/<repo>/pulls/<number> -F body=@<body file>
```

### The body

Follow the sections of the pull request template, and add the first-session report:

- **Summary:** what the pull request establishes, a line for each: the product specification; the stack decision, in a sentence; the roadmap, with its number of phases and sub-issues and the scaffold sub-issue's number; the agent guide and its entry points; the contributing guide, the security policy and the templates; the shipped workflows; the hygiene files.
- **Linked Issue:** say that it closes no issue. Do not write `Closes #<number>`: merging would close that issue, and this pull request completes no sub-issue.
- **Type of Change:** `docs`.
- **Testing & Verification:** the readiness check, whose report follows.
- **Project Invariants:** N/A, documentation only.
- **First-session report:**
  - the readiness check's output, produced as described below;
  - every step still waiting on the owner: each refused step `apply` listed for the owner, with its command and settings path, and each item the check reports as unverified, which the owner must confirm;
  - every decision waiting on the owner: each detail stated as a labelled assumption in the playback at Stage 1, such as a working title, for the owner to confirm or change;
  - both recorded approvals: the owner's words at Gate 1 and at Gate 2, with who gave them and when, as stored in `scaffold/session/approvals.json`;
  - anything not available on this repository, with the reason the check gives.

### Producing the report

Run `scaffold/first-session check --format markdown`. It prints a `### First-session readiness` heading, a summary line and a table with every item's result and detail. Paste it into the body as it is. Do not edit a result: the owner relies on the report as evidence, and an unverified item reported as passing is exactly what the check exists to prevent.

The workflow job `First-session readiness` runs the same check on the pull request and adds its report to the run's summary. Its token cannot read administration settings, so it lists those as unverified, which is expected; it is evidence for the owner, not a required check.

### Keeping the body current

Update the report in the body whenever it changes:

- after the owner completes a refused step, run `scaffold/first-session check` again;
- when GitHub tells the owner that a feature is not available to this private repository, record its answer with `scaffold/first-session record unavailable <ID> --text "<GitHub's message>"`, as the playbook's "When a feature is not available" describes, and run the check again;
- only the seven repository settings `G-RULESET`, `G-MERGE-SETTINGS`, `G-SECRET-SCANNING`, `G-PUSH-PROTECTION`, `G-DEPENDABOT-ALERTS`, `G-DEPENDABOT-UPDATES` and `G-VULN-REPORTING` can be confirmed by the owner, and only after the owner has turned the setting on. When the check reports one of them as unverified and the owner confirms it is on, record their words with `scaffold/first-session record confirm <ID> --text "<the owner's words>"` and run the check again; the item is then reported as confirmed by the owner, never as verified. An unverified item outside these seven cannot be confirmed: fix whatever stops the check reading it (usually `gh` access) and run the check again;
- after `finish`, replace the report with the final one it prints.

Update the body through the REST API as well:

```
gh api -X PATCH repos/<owner>/<repo>/pulls/<number> -F body=@<body file>
```

### Never approve or merge

You never approve or merge the pull request, and you never close or delete an issue. The owner merges. Their review and merge is the moment they accept the direction and the documents, and an approval from the agent that wrote them would be no review at all.

When the owner is satisfied with the pull request, Stage 8's `finish` removes Scaffold from the branch in two commits. Push them and update the body with the final report; then the pull request is ready for the owner to merge.

## The bar

- The head branch and the title conform, so the `PR Conventions` check and `G-PR` pass.
- The body lets the owner decide without reading the session: what changed, the evidence, and what waits on them.
- The report is the tool's output, unedited and current.
- Nothing in the body presents an unverified or owner-confirmed item as verified.
- The body closes no issue.

## What the check looks for

The body is not checked, and no headings are matched. `G-PR` passes when the pull request recorded with `record pr` is open, its base branch is the default branch, its head branch matches `^docs/[a-z0-9][a-z0-9._-]*$`, and its title matches `^docs(\([a-z0-9._-]+\))?!?: .+`. With no pull request recorded, it fails and says how to record one. With a head branch that does not conform, it fails and prints the command with which the owner can create a conforming branch.

## Example

Lendwell's docs pull request, from the branch `docs/first-session`, titled `docs: establish the product spec, stack decision and roadmap to v1.0.0`. Its body, with the report shortened:

````markdown
## Summary

Establishes Lendwell's direction before any code is written:

- Product specification (`docs/PRODUCT.md`): booking for community tool libraries, with three guarantees.
- Stack decision (`docs/adr/0001-single-service-relational-database.md`): one web service on a relational database.
- Roadmap to `v1.0.0` (`docs/ROADMAP.md`): 2 phases and 3 sub-issues in the `v1.0.0` milestone, starting with the scaffold sub-issue, #2.
- Agent guide (`AGENTS.md`) with its Claude Code and Copilot entry points.
- Contributing guide, security policy, pull request and issue templates, and code owners.
- The PR conventions, secret scan and CodeQL workflows, Dependabot, and the hygiene files.

## Linked Issue

None. This pull request sets up the roadmap and closes no issue.

## Type of Change
- [ ] `feat` — New feature or capability
- [ ] `fix` — Bug fix
- [x] `docs` — Documentation only
- ...the other boxes, unticked...

## Testing & Verification

The readiness check below.

## Project Invariants (check all that apply)
- [x] N/A (docs or chore only)

## First-session report

### First-session readiness

33 passed, 0 failed, 0 not available, 2 unverified, 0 confirmed by owner

...the table, exactly as the tool printed it...

### Waiting on the owner

- `G-DEPENDABOT-ALERTS` and `G-DEPENDABOT-UPDATES`: my credential could not read these settings. Please check Settings → Advanced Security and tell me whether Dependabot alerts and Dependabot security updates are on.

### Approvals

- Gate 1, by `octo` on 2026-12-09: "Approved, go with the single service."
- Gate 2, by `octo` on 2026-12-09: "Approved."

### Not available on this repository

Nothing.
````

## See also

Optional reading: `baas.to`'s contributing guide and pull request template, which set the conventions this pull request follows. Nothing here depends on opening them: [CONTRIBUTING.md](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/CONTRIBUTING.md), [.github/PULL_REQUEST_TEMPLATE.md](https://github.com/edward-sf/baas.to/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/.github/PULL_REQUEST_TEMPLATE.md).
