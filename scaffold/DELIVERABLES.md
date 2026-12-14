# First-session deliverables

This list is the contract of the first session: it is done when every item below passes or is not available to the repository. An item is not available only when GitHub says so: `scaffold/first-session apply` records GitHub's answer itself where it gets one, and on a private repository the agent records the answer the owner quotes with `scaffold/first-session record unavailable`. The only exception is the seven repository settings `G-RULESET`, `G-MERGE-SETTINGS`, `G-SECRET-SCANNING`, `G-PUSH-PROTECTION`, `G-DEPENDABOT-ALERTS`, `G-DEPENDABOT-UPDATES` and `G-VULN-REPORTING`: when the check cannot read one of them, the owner may confirm it after turning it on, and it then counts as confirmed by the owner. No other item can be confirmed. `scaffold/first-session check` reports against these IDs.

| ID | Deliverable | How it is verified |
| :--- | :--- | :--- |
| `P-GATE-1` | Direction approved by the owner (Gate 1) | The owner's approval of Gate 1 is recorded with `scaffold/first-session record gate 1`. |
| `P-GATE-2` | Roadmap approved by the owner (Gate 2) | The owner's approval of Gate 2 is recorded with `scaffold/first-session record gate 2`. |
| `F-README` | Product README | `README.md` has every section its spec requires, each with content. |
| `F-LICENSE` | License | `LICENSE` exists and is not empty, unless the manifest declares the project proprietary. |
| `F-PRODUCT` | Product specification | `docs/PRODUCT.md` has every section its spec requires, each with content. |
| `F-ADR` | Stack decision (ADR-0001) | There is exactly one `docs/adr/0001-*.md`, with `Status`, `Date` and `Decision` lines near its top, every required section, and at least three table rows that link to a source. |
| `F-ROADMAP` | Roadmap to v1.0.0 | Every phase and issue of the manifest is in the lock with the milestone, and `docs/ROADMAP.md` is exactly what the tool renders from them. |
| `F-AGENTS` | Agent guide | `AGENTS.md`, without its banner, has every required section and points to `docs/PRODUCT.md`, `docs/ROADMAP.md`, `docs/adr/`, `CONTRIBUTING.md` and `SECURITY.md`. |
| `F-CLAUDE` | Claude Code entry point | `CLAUDE.md` has a line that is exactly `@AGENTS.md`. |
| `F-COPILOT` | Copilot entry point | `.github/copilot-instructions.md` mentions `AGENTS.md` and has at least three non-blank lines. |
| `F-CONTRIBUTING` | Contributing guide | `CONTRIBUTING.md` exists and keeps all the fixed text of its template. |
| `F-SECURITY` | Security policy | `SECURITY.md` exists and keeps all the fixed text of its template. |
| `F-CODEOWNERS` | Code owners | `.github/CODEOWNERS` is exactly the file the tool renders. |
| `F-ISSUE-TEMPLATES` | Issue templates | `config.yml` and `bug_report.yml` are exactly the files the tool renders, and `feature_request.yml` is unchanged from the template. |
| `F-PR-TEMPLATE` | Pull request template | `.github/PULL_REQUEST_TEMPLATE.md` exists and keeps all the fixed text of its template. |
| `F-PR-CONVENTIONS` | PR conventions check | `.github/workflows/pr-conventions.yml` is unchanged from the template. |
| `F-SECRET-SCAN` | Secret scan workflow | `.github/workflows/secret-scan.yml` is unchanged from the template. |
| `F-CODEQL` | CodeQL workflow | `.github/workflows/codeql.yml` is unchanged from the template, or, where code scanning is not available, the file is absent and the reason is shown. |
| `F-DEPENDABOT` | Dependabot configuration | `.github/dependabot.yml` is unchanged from the template. |
| `F-HYGIENE` | Repository hygiene files | `.editorconfig`, `.gitattributes` and `.gitignore` exist. |
| `F-MARKERS` | No unwritten sections | No tracked file outside `scaffold/` contains a Scaffold marker. |
| `F-PATHS` | Nothing outside the allowed paths | Every tracked file is a root markdown file, a license, a hygiene dotfile, or under `docs/`, `.github/` or `scaffold/`, and `.github/workflows/` holds only the four shipped workflows. |
| `G-LABELS` | Labels | Every label the manifest calls for exists with its description. |
| `G-MILESTONE` | Milestone v1.0.0 | The milestone in the lock exists, is titled `v1.0.0` and has the manifest's description. |
| `G-EPICS` | Phase epics | Each phase's epic has the expected title, body and milestone, and at least the expected labels. |
| `G-SUB-ISSUES` | Sub-issues | Each sub-issue has the expected title, body, milestone and labels, and is linked under its epic. |
| `G-SCAFFOLD-ISSUE` | Scaffold sub-issue | The scaffold sub-issue is linked under the `v0.1.0` epic. |
| `G-RULESET` | Protect main ruleset | An active `Protect main` ruleset on the default branch blocks deletion and force pushes, requires linear history, a pull request with resolved threads and the manifest's approval count, and strict status checks that include `PR Conventions` and `Secret scan`. Where GitHub does not offer rulesets to the repository, such as a private one on the GitHub Free plan, it is not available while no such ruleset exists; one that exists and falls short fails. |
| `G-MERGE-SETTINGS` | Merge settings | The repository's merge settings have the expected values: squash merge with the PR title and the commit messages (`allow_squash_merge=true`, `squash_merge_commit_title=PR_TITLE`, `squash_merge_commit_message=COMMIT_MESSAGES`), no merge commits (`allow_merge_commit=false`), head branches deleted on merge (`delete_branch_on_merge=true`). |
| `G-SECRET-SCANNING` | Secret scanning | GitHub reports secret scanning as enabled. |
| `G-PUSH-PROTECTION` | Push protection | GitHub reports secret scanning push protection as enabled. |
| `G-DEPENDABOT-ALERTS` | Dependabot alerts | GitHub answers that vulnerability alerts are enabled. |
| `G-DEPENDABOT-UPDATES` | Dependabot security updates | GitHub reports Dependabot security updates as enabled. |
| `G-VULN-REPORTING` | Private vulnerability reporting | GitHub reports private vulnerability reporting as enabled; on a private repository it is not available. |
| `G-PR` | Docs pull request | The pull request recorded with `scaffold/first-session record pr` is open, against the default branch, from a `docs/` branch, with a Conventional Commit `docs` title. |
