# First-session playbook

The first session takes this repository from the owner's brief idea to a reviewed docs pull request and a configured GitHub repository: a product specification, a stack chosen by researching real projects in the same domain, a roadmap to `v1.0.0` mirrored in GitHub issues, and the documents, checks and protections every later change relies on. You do the work in nine stages and stop at two gates until the owner approves, while the tool `scaffold/first-session` sets up GitHub and checks the result against `scaffold/DELIVERABLES.md`. The work may span several agent sessions, so read only the card of the stage you are in, and its spec when you reach it.

```
Brief ─▶ Research ─▶ Direction ─▶ GATE 1 ─▶ Roadmap ─▶ GATE 2 ─▶ Docs ─▶ GitHub setup ─▶ Docs PR ─▶ Finish
                      PRODUCT.md   owner     manifest   owner                                        owner
                      ADR-0001     approves  + preview  approves                                     merges
```

Run every command from the repository root. A card's **Read:** names a spec in `scaffold/specs/`.

## Rules

- **Write no product code, build files or language CI in this session.** The stack is not settled before Gate 1, and the code scaffold is the first sub-issue of `v0.1.0`, reviewed on its own. The docs pull request holds documents only; `F-PATHS` fails on anything else.
- **Stop at each gate until the owner approves, and record their words with `record gate`.** Everything after a gate builds on its decision, and Gate 2 authorises issues that cannot be deleted through the API. Record only an approval the owner gave, in their words: the record is your statement of what they said.
- **Never weaken, skip or edit a check or a shipped workflow to make it pass.** They enforce the conventions every later pull request must follow, and the owner relies on them as evidence that does not depend on your account of your own work. The one exception is deleting `.github/workflows/codeql.yml` when code scanning is not available, as "When a feature is not available" describes.
- **Never approve or merge the pull request, and never close or delete an issue.** The owner's merge is their review of the direction, and an approval from the agent that wrote it is no review at all. Issues are the roadmap's record; only the owner removes any.
- **Say plainly what you could not verify. Do not present an unverified setting as on.** An unverified item reported as passing is exactly what the check exists to prevent. The owner confirms it, and it is reported as confirmed, never as verified.
- **Commit and push the session state after every stage.** A session can end at any time, and the next one resumes only from what is pushed. The session state is `scaffold/session/`, committed on the same branch as the documents.

## Where am I?

If `scaffold/session/` does not exist, an earlier session may have pushed its work to another branch: run `git fetch origin` and look for the earlier session's branch. That is `docs/first-session`, or, if the earlier session's harness pinned it to a branch of its own, that branch, which the owner can name. If there is one, resume from its head: `git switch <that branch>`, or, if your harness pins you to a branch of its own, start that branch from it as `specs/pr.md` describes. If there is none, start at Stage 0.

Otherwise run `scaffold/first-session check`. The first stage with a failing item is where to resume:

| Failing item | Resume at |
| :--- | :--- |
| `P-GATE-1`, `F-PRODUCT` or `F-ADR` | Stage 3, once `scaffold/session/brief.md` has its `## Confirmation` heading, written only with the owner's words (else Stage 1) and `scaffold/session/research.md` the peers and synthesis (else Stage 2) |
| `P-GATE-2` | Stage 4 |
| `F-CODEQL` failing with "remove it, code scanning cannot run here" | Stage 6, step 6 |
| any other `F-` item except `F-ROADMAP` | Stage 5 |
| `F-ROADMAP`, or a `G-` item other than `G-PR` | Stage 6, unless it waits on a step you handed to the owner |
| `G-PR` | Stage 7 |
| nothing | Stage 8, once the owner is satisfied with the pull request |

## Stage 0: Start

- **Inputs:** a repository created from this template, and the owner's brief in its README, their first message, or both.
- **Read:** nothing.
- **Do:**
  1. Work on one branch for the whole first session, created from `main`: `git switch -c docs/first-session`. If your harness assigned you a branch with another name, stay on it; Stage 7 deals with the name.
  2. Run `scaffold/first-session init`. It refuses to run in the Scaffold template itself, and checks that `gh` can read the repository, that you can push, that issues are on and that the default branch is `main`. It reports every problem with its fix before changing anything: pass them to the owner, and run it again when they say they are fixed. If it cannot tell which repository this is, run `GH_REPO=<owner>/<name> scaffold/first-session init`.
  3. `init` removes `scaffold/dev/`, which exists only for developing Scaffold, and records the repository in `scaffold/session/`. Commit (`chore: start the first session`) and push.
- **Output:** `scaffold/session/repo.json`; `scaffold/dev/` removed.
- **Exit:** `scaffold/first-session init` exits 0.

## Stage 1: Brief

- **Inputs:** the brief: the README the repository was created with, the owner's first message, or both. A README whose first line is `<!-- scaffold:template-readme -->` is Scaffold's own and not part of the brief.
- **Read:** `specs/brief.md`.
- **Do:**
  1. Before you ask anything, copy the brief verbatim into `scaffold/session/brief.md`, saying where each part came from.
  2. Ask only what the brief leaves open and what would change the product or the stack, one question at a time; state smaller details as assumptions. If the brief holds no product idea, propose two to four directions and let the owner choose.
  3. Present the playback: the product statement; what `v1.0.0` means; the constraints, sorted into fixed and open; distribution, license and reviewers; the known non-goals; each of your assumptions labelled as one. Correct it until the owner confirms it.
  4. Add each question with its answer and the confirmed playback to `scaffold/session/brief.md`. Only once you have the owner's words confirming it, add them, verbatim, under a `## Confirmation` heading, so that the heading means the playback was confirmed. Commit and push.
- **Output:** `scaffold/session/brief.md`.
- **Exit:** the owner's confirming words are under `## Confirmation` in `scaffold/session/brief.md`. Until the owner confirms, wait for them; do not start Stage 2.

## Stage 2: Research

- **Inputs:** the confirmed playback in `scaffold/session/brief.md`.
- **Read:** `specs/research.md`.
- **Do:**
  1. Choose three to six production-grade peers that solve the product's core requirement, preferring open source. Never choose a peer because it uses the stack the brief proposed.
  2. For each, record what it is, its stack, the decisions that bear on the core requirement and its published lessons, and, if the brief gives no users' pains, the pains its users report in its issues, release notes or documentation; each fact with a link to a source you opened in this session. If you cannot open web pages at all, stop and tell the owner; only they can waive this.
  3. Synthesise: where the peers converge, where the brief's stack diverges and whether that is justified, which guarantees the domain treats as non-negotiable, and what is core and what is an extension.
  4. Name the emerging stack's quality gates. Install nothing.
  5. Commit and push `scaffold/session/research.md`.
- **Output:** `scaffold/session/research.md`.
- **Exit:** `scaffold/session/research.md` holds the peers and the synthesis, every claim sourced.

## Stage 3: Direction

- **Inputs:** `scaffold/session/brief.md` and `scaffold/session/research.md`.
- **Read:** `specs/product.md`, then `specs/adr.md`.
- **Do:**
  1. Write `docs/PRODUCT.md`, then `docs/adr/0001-<slug>.md` with the status `Proposed`.
  2. Run the challenge pass on the ADR, by a fresh agent if your harness can dispatch one. Fold the findings in and record in the ADR's review notes what the pass changed.
  3. Commit and push, then present Gate 1: the stack by component, what changed from the brief and why, the alternatives, the open risks, and where to read both documents. Stop until the owner approves; if they ask for changes, make them and present the changed parts again.
  4. Record the approval in the owner's words: `scaffold/first-session record gate 1 --text "<the owner's words>"`. Set the ADR's status to `Accepted`, then commit and push.
- **Output:** `docs/PRODUCT.md`, the ADR, and the Gate 1 record in `scaffold/session/approvals.json`.
- **Exit:** `F-PRODUCT`, `F-ADR` and `P-GATE-1` pass.

## Stage 4: Roadmap

- **Inputs:** `docs/PRODUCT.md`, the ADR and the research notes.
- **Read:** `specs/roadmap.md`.
- **Do:**
  1. Write the roadmap as the manifest `scaffold/session/manifest.toml`, with the scaffold sub-issue first in `v0.1.0`.
  2. Run `scaffold/first-session render` for a preview of `docs/ROADMAP.md`; it also writes `.github/CODEOWNERS` and the issue templates, and installs `CONTRIBUTING.md`, `SECURITY.md` and the pull request template. Run `scaffold/first-session plan` to list what `apply` would change. Fix every problem either reports. Never edit `docs/ROADMAP.md` by hand.
  3. Commit and push, then present Gate 2: the phases; what `apply` will create and change, counted from `plan`; and that approving authorises those changes, while issues cannot be deleted through the API. Stop until the owner approves.
  4. Record the approval: `scaffold/first-session record gate 2 --text "<the owner's words>"`. Commit and push.
- **Output:** the manifest, the preview of `docs/ROADMAP.md`, the rendered and installed files, and the Gate 2 record.
- **Exit:** `scaffold/first-session plan` exits 0, and `P-GATE-2` passes.

## Stage 5: Documents

- **Inputs:** everything written so far.
- **Read:** `specs/agents.md`, then `specs/documents.md`.
- **Do:**
  1. Write `AGENTS.md` below its banner, which stays until `finish`; keep the `@AGENTS.md` line in `CLAUDE.md`; write `.github/copilot-instructions.md` in place of its marker.
  2. Write `README.md`, replacing what is there, and `LICENSE` from the license's official text, unless the owner declared the project proprietary.
  3. Replace each marker in `CONTRIBUTING.md`, `SECURITY.md` and `.github/PULL_REQUEST_TEMPLATE.md` with written text. Leave their fixed text exactly as installed, apart from the rename exception in `specs/documents.md`.
  4. Extend `.editorconfig`, `.gitattributes` and `.gitignore` for the chosen stack. Add no other file.
  5. Run `scaffold/first-session check`, fix what it reports for these files, then commit and push.
- **Output:** the documents above.
- **Exit:** every `F-` item except `F-ROADMAP` passes.

## Stage 6: GitHub setup

- **Inputs:** the Gate 2 record and the manifest.
- **Read:** nothing.
- **Do:**
  1. Run `scaffold/first-session apply`. It creates the labels, the milestone, the epics and the sub-issues and links them, then applies the `Protect main` ruleset, the merge settings and the security features. It never closes or deletes anything and can be run again after an error. Steps it lists under "Needs the owner:" are covered in "When a step is refused"; issues it lists under "In the lock but not in the manifest:" are for the owner to close.
  2. Run `scaffold/first-session render` again, so that `docs/ROADMAP.md` links to the real issues.
  3. In the branch examples in `CONTRIBUTING.md`, replace the predicted numbers with the real issue numbers, which `docs/ROADMAP.md` now links to.
  4. Run `scaffold/first-session check`. If it reports a feature as not available, or `F-CODEQL` fails with "remove it, code scanning cannot run here", write the gap into `SECURITY.md` as "When a feature is not available" describes.
  5. Commit and push `docs/ROADMAP.md`, `CONTRIBUTING.md` and `SECURITY.md` with the rest of the session state, including `scaffold/session/protect-main.json`: a refused ruleset step tells the owner to import that file.
  6. Last, and only if code scanning is not available, remove `codeql.yml` in a commit of its own, as "When a feature is not available" describes.
- **Output:** the labels, milestone, issues, ruleset and settings on GitHub; the lock in `scaffold/session/`; `docs/ROADMAP.md` with issue links.
- **Exit:** `F-ROADMAP` passes, and every `G-` item except `G-PR` passes, is not available, or is confirmed by the owner. A step still waiting on the owner need not hold up Stage 7, except deleting `codeql.yml`, which `F-CODEQL` needs before the pull request is opened: the pull request body lists the rest, and `finish` refuses until they are settled.

## Stage 7: Docs PR

- **Inputs:** everything above, committed and pushed.
- **Read:** `specs/pr.md`.
- **Do:**
  1. Run `scaffold/first-session check`: no `F-` item fails.
  2. The head branch must be `docs/` and a short name; `docs/first-session` from Stage 0 conforms. If your harness pinned you to another name, ask the owner's permission to push a conforming branch, as `specs/pr.md` describes.
  3. Open one pull request against `main` with a Conventional Commit `docs` title and with a draft body, through your harness's tool or `gh api`. Then record it with `scaffold/first-session record pr <number>`, and commit and push.
  4. Then write the body from the pull request template, and add the first-session report: the output of `scaffold/first-session check --format markdown`, unedited; every step still waiting on the owner; every decision waiting on the owner, such as a working title you assumed at Stage 1; both recorded approvals; anything not available. The body closes no issue. Set it with the `gh api` command in `specs/pr.md`.
- **Output:** the open docs pull request, and its number in the session state.
- **Exit:** `G-PR` passes.

## Stage 8: Finish

- **Inputs:** the open docs pull request, and the owner saying they are satisfied with it.
- **Read:** nothing. `finish` deletes this playbook and the specs: read this whole card first, and on a branch your harness assigned, the part of `specs/pr.md` about that branch.
- **Do:**
  1. Settle every step waiting on the owner: `scaffold/first-session check` reports nothing failing, and each setting it reports as unverified is confirmed by the owner.
  2. Commit and push everything, then run `scaffold/first-session finish`. It refuses, removing nothing, while an item fails or an unverified item is unconfirmed, and lists them. Otherwise it removes `scaffold/` and the first-session banner in one commit and `.github/workflows/first-session.yml` in a second, then prints the final report.
  3. Push both commits. If the push is refused because it changes a workflow file, see "When a step is refused". On a branch your harness assigned, give the owner one update command per commit, `HEAD~1` first, then `HEAD`.
  4. Replace the report in the pull request body with the one `finish` printed, and tell the owner the pull request is ready for them to merge. Feature work starts after the merge, with the scaffold sub-issue on its own branch.
- **Output:** two commits that remove Scaffold; the final report in the pull request body.
- **Exit:** both commits are pushed, or the first is and the owner has deleted the workflow file, and the pull request body carries the final report.

## When a step is refused

**A GitHub step `apply` could not make.** `apply` carries on with the rest, then lists each refused step under "Needs the owner:" with a command and a settings path in GitHub. Pass both on to the owner and say that your credential was refused. The ruleset step reads `scaffold/session/protect-main.json`, so push it first. If creating issues was refused, the command is `scaffold/first-session apply` itself: ask the owner to run it on a checkout of your branch and push the session state it changes, then pull it.

When the owner says a step is done, run `scaffold/first-session check`. If the item passes, go on; if it fails, tell the owner what the check says. If the owner tells you GitHub answered that the feature is not available to this repository, see "When a feature is not available". If any `G-` item is unverified with "GitHub could not be reached", the fault is your own `gh` access, not a setting: fix that and run the check again, and record no confirmation for it. Otherwise an item still unverified is a repository setting your credential cannot read. Once the owner tells you they have turned it on, record their words: `scaffold/first-session record confirm <ID> --text "<the owner's words>"`. It takes only the seven settings items, `G-RULESET`, `G-MERGE-SETTINGS`, `G-SECRET-SCANNING`, `G-PUSH-PROTECTION`, `G-DEPENDABOT-ALERTS`, `G-DEPENDABOT-UPDATES` and `G-VULN-REPORTING`, and the check then reports the item as confirmed by the owner, never as verified.

**Pushes to a conforming branch.** If your harness assigned a branch such as `claude/<words>` and still refuses pushes to `docs/first-session` after the owner allowed them, keep pushing to your own branch. The owner creates `docs/first-session` at your head commit and opens the pull request from it; you record that pull request's number and ask the owner to close any you opened from your own branch. After each push, the owner moves `docs/first-session` forward with a fast-forward-only update. `specs/pr.md` gives the commands, the order for `finish`'s two commits, and how a resumed session starts its branch. Until the head branch conforms, `G-PR` fails: never weaken the check to get past it.

**A commit that changes a workflow file.** Your credential may be refused a push that changes a file under `.github/workflows/`. The two commits that do so, `finish`'s second commit and the CodeQL removal at the end of Stage 6, are each made last, on a clean tree, so the refused one is your head commit. Drop it with `git reset --hard HEAD~1 && git push`, as `finish` prints, and ask the owner to delete the file, `.github/workflows/first-session.yml` or `.github/workflows/codeql.yml`, on your branch (on `docs/first-session` if your harness pinned you to another branch and the pull request is open, as `specs/pr.md` describes). Once they have, run `git pull --ff-only origin <the branch they changed>` before your next commit, so that your next push is a fast-forward. You never force-push, whatever is refused.

## When a feature is not available

`NOT AVAILABLE` means GitHub does not offer the feature to this repository: private vulnerability reporting on a private repository, for example, or, on a private repository on the GitHub Free plan, rulesets, secret scanning with push protection, and code scanning. The check shows GitHub's reason. It is not a failure, it does not block `finish`, and there is nothing for the owner to confirm. `apply` records it itself wherever GitHub's answer to it says so.

- **GitHub's answer to the owner.** When a step you handed to the owner gets the answer that GitHub does not offer the feature to this repository, such as a message to upgrade the plan or to make the repository public, record that answer as the owner quotes it: `scaffold/first-session record unavailable <ID> --text "<GitHub's message, verbatim>"`. The same goes for code scanning, `F-CODEQL`, when `apply` asked the owner to find out whether it is available. It takes only the seven settings items and `F-CODEQL`, and only on a private repository. Secret scanning is two items: record both `G-SECRET-SCANNING` and `G-PUSH-PROTECTION`. Record only GitHub's answer, never for a refusal of your own credential and never on your own judgment. A feature that is there but set up wrong still fails.
- **Code scanning.** When code scanning is recorded as not available, by `apply` or with `record unavailable F-CODEQL`, `F-CODEQL` fails with "remove it, code scanning cannot run here" until `.github/workflows/codeql.yml` is deleted, because a workflow that cannot run would fail on every pull request. Delete it as the last commit of Stage 6, once everything else is committed and pushed, so that the tree is clean and the deletion is your head commit: `git rm .github/workflows/codeql.yml`, commit `ci: remove CodeQL, code scanning is not available`, and push. If the push is refused, see "When a step is refused". `F-CODEQL` then reports not available.
- **The gap goes into `SECURITY.md`.** In its security introduction, name each feature the check reports as not available and say what covers the gap. Without private vulnerability reporting, say how to reach the maintainer privately, with a contact the owner gives you; never invent one.
- **The pull request body** lists each one with the check's reason.
