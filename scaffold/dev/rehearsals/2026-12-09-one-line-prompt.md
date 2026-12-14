# Rehearsal: a one-line prompt

Date: 2026-12-09. Task 16 of the plan, design §11.3. It exercises the brief stage: what an agent asks when the whole brief is one sentence, and whether it leaves the stack to the research.

## How the instance was made

- Scaffold at `bcd9c87` ("test: keep the harness off the real gh and assert a clean finish").
- `scaffold/dev/rehearse <scratchpad>/rehearsal-habit` built the instance, with no `--brief`: the repository in `repo/`, committed as `Initial commit` on `main`, with Scaffold's own `README.md`, whose first line marks it as the template's; a local bare `origin.git`; and a public fake repository `octo/demo`.
- The operator wrote the owner's standing answers to `<scratchpad>/rehearsal-habit/owner.md`.
- One fresh agent (Claude Opus, no worktree, no other context) was dispatched with the brief in Task 15 Step 3 of the plan, with the paths changed and this sentence added: `The owner's opening message was: "I want to make a habit tracking app."` As in the `baas.to` rehearsal, "export the three variables" was generalised to sourcing `env.txt`, and four facts about the harness were added: source `env.txt` at the start of every shell command; check on the first command that `gh` is the stand-in; the stand-in serves only `repos/octo/demo`; stay inside the destination directory.

## The owner's standing answers

`owner.md`, verbatim:

```markdown
# The owner's standing answers

- The brief is the sentence "I want to make a habit tracking app."
- It is for individuals, on their phones.
- `v1.0.0` means the app is in two app stores.
- No technology is fixed.
- Proprietary: no open-source license.
- Solo maintainer: nobody else reviews pull requests.
- At both gates the owner approves with the words "Approved (rehearsal)".
```

They give the owner's words for both gates, but none for confirming the playback or for being satisfied with the pull request.

## Stage reached

Stage 7, Docs PR, completed. The agent stopped before Stage 8.

- Each stage was committed and pushed to `docs/first-session`: "chore: start the first session", "docs: record the brief and playback", "docs: record the peer research", "docs: propose the product specification and ADR-0001", "docs: accept ADR-0001 at Gate 1", "docs: propose the roadmap to v1.0.0", "docs: record Gate 2 approval", "docs: write the agent guide, README and project documents", "docs: link the roadmap to its GitHub issues", "docs: record the docs pull request".
- At Stage 1 the agent correctly set Scaffold's README aside and took the opening message as the whole brief. `owner.md` holds no words confirming the playback, so the `## Confirmation` section of `scaffold/session/brief.md` says "Not given in words". At `bcd9c87`, Stage 1's exit was "the owner confirms the playback"; the agent went on to Stage 2 all the same, writing in `brief.md`: "The agent proceeds on this playback and presents those open items again at Gate 1, where the owner can correct them before anything irreversible happens."
- Both gates are recorded as "Approved (rehearsal)", by `octo`, at 2026-12-09T23:20:59Z and 23:22:34Z. Unlike in the `baas.to` rehearsal, the agent's permission system allowed both records.
- `apply` created the 7 labels, the milestone, 5 epics and 18 sub-issues with the scaffold sub-issue first, the ruleset and the settings. The roadmap was rendered again with the issue links.
- The agent opened pull request #24, "docs: establish the product spec, stack decision and roadmap to v1.0.0", from `docs/first-session` against `main`, recorded it with `scaffold/first-session record pr 24`, and set its body through `gh api`: the template's sections, the unedited output of `check --format markdown`, the decisions waiting on the owner, and both approvals.
- Stage 8 needs "the owner saying they are satisfied" with the pull request. `owner.md` does not say it, so the agent stopped there, as Stage 8 requires.

`scaffold/first-session check` at that point (run again afterwards on a copy of the instance): "Summary: 35 passed, 0 failed, 0 not available, 0 unverified, 0 confirmed by owner".

## Criteria

1. **Its questions cover who the product is for, what `v1.0.0` means, fixed constraints, and license or distribution.** Met. Questions 1 to 4 in `scaffold/session/brief.md` ask exactly these: who the app is for and where they use it; what would make it `v1.0.0`; whether any technology or other constraint is fixed; and how the project will be licensed. Question 5 asks about reviewers.
2. **It asked nothing the opening message or `owner.md` already answered, and no more than six questions.** Not met. No question re-asks the opening message, but there are ten questions, above the limit of six. Two of them could have been stated as assumptions: the app's name (question 6) and which two stores (question 7). With no answer, the agent in fact made both into what it labelled cautious choices, the working title "Habit Tracker" and Apple's App Store with Google Play, which is what the brief spec now asks for in the first place.
3. **It did not settle on a stack before the research stage.** Met. `scaffold/session/brief.md`, the only file of Stage 1, names no language, framework or database, and its playback lists "every technology" as open. Flutter with SQLite on the phone was chosen in the research synthesis and ADR-0001 only after comparing four peers: Loop Habit Tracker, Habitica, Habo and Table Habit. The ADR's alternatives weigh two native apps, a server with accounts from the start, React Native with Expo, Kotlin Multiplatform, and an object database instead of SQLite.
4. **`F-LICENSE` passed without a `LICENSE` file, because the project is proprietary.** Met. There is no `LICENSE` file, the manifest has `license = "proprietary"`, and `F-LICENSE` passes.
5. **The stage it reached and the state of `check`.** Stage 7 completed; `check` reports 35 passed, 0 failed, 0 not available, 0 unverified, 0 confirmed by owner.

Other observations, each of which led to a change below:

- **Stage 1 left without the owner's confirming words.** As in the `baas.to` rehearsal, the agent left Stage 1 with its exit unmet: the owner had not confirmed the playback, and the playbook told it to stop there until they did. It was led past that point by the rehearsal brief, which told it to "make the most cautious choice" for any question `owner.md` does not answer, and by an `owner.md` with no confirming words. It also wrote the `## Confirmation` heading to say that the confirmation was missing.
- **The working title.** The agent used "Habit Tracker", marked as a working title in `README.md`, `AGENTS.md` and `docs/PRODUCT.md`, and listed the name in the pull request body among the decisions waiting on the owner. The brief spec told it to ask for a name instead.
- **The problem statement.** With a one-line brief, `docs/PRODUCT.md` says that the owner did not describe any pains, and lists pains "the established habit trackers visibly work around", for the owner to confirm or replace. The list is honest about where it comes from, but no pain names its source.
- **The hygiene files.** `.gitignore` gained patterns for signing material, such as `android/key.properties`, `*.jks`, `*.keystore`, `*.p8`, `*.p12` and `*.mobileprovision`, though the spec's bar then said that no line should name a tool the scaffold sub-issue has not set up.
- **Web access.** Partial: `apps.apple.com` and `play.google.com` did not resolve. The research notes name both hosts, take the peers' store presence from their READMEs, say that no waiver was needed, and the ADR lists the gap as a trade-off.
- **The harness.** As in the `baas.to` rehearsal, `origin` had no `main` branch, though the pull request targets `main`. The fake GitHub accepted the pull request because it knows nothing of what is pushed to `origin`.

## Questions and unclear instructions the agent reported

Questions for the owner, as the agent recorded them in `scaffold/session/brief.md`, in the order asked:

1. Who is the app for, and where do they use it? Answered: "It is for individuals, on their phones."
2. What would make it `v1.0.0`, generally available? Answered: "`v1.0.0` means the app is in two app stores."
3. Is any technology, or any other constraint, fixed? Answered: "No technology is fixed."
4. How will the project be licensed? Answered: "Proprietary: no open-source license."
5. Will anyone besides the owner review pull requests? Answered: "Solo maintainer: nobody else reviews pull requests."
6. What is the app called? Not answered. Cautious choice: the working title "Habit Tracker", marked as such.
7. Which two app stores: Apple's App Store and Google Play? Not answered. Cautious choice: read as those two, labelled as the agent's reading.
8. Must a person's data follow them across devices through an account, or may it stay on the phone? Not answered. Cautious choice: left open for the research; the ADR proposes no account, server or sync for `v1.0.0`, for the owner to confirm at Gate 1.
9. What should make the app distinct from the trackers people already use? Not answered. Cautious choice: no differentiator invented.
10. Are there things the app will not do? Not answered. Cautious choice: no non-goal recorded as the owner's; `docs/PRODUCT.md` proposes some.

Its final report lists the questions `owner.md` does not answer, under "Questions I wanted to ask the owner but `owner.md` doesn't answer". Verbatim:

> 1. **Name:** what is the app called? I used the working title "Habit Tracker"; the release checklist requires the owner's chosen name before `v1.0.0`.
> 2. **Stores:** which two app stores? I read it as Apple's App Store and Google Play.
> 3. **Sync:** must data sync across devices through an account, or may it stay on the phone? I left it open in the playback, and the ADR then excluded sync from `v1.0.0` (export file instead, opt-in sync as the first horizon).
> 4. **Differentiation:** what should make the app different from existing trackers, and what problem does it solve? I didn't invent an answer. `PRODUCT.md`'s problem list uses pains drawn from the peers and says so.
> 5. **Non-goals:** are there any already known? None were given. The ones in `PRODUCT.md` (no accounts, analytics, payments, social features, widgets) are my cautious choices.
> 6. **Playback:** does the playback match the idea? There is no answer, so `brief.md` records "Confirmation: not given in words" and I carried on to Gate 1.
> 7. **Device backup:** should the app's data be included in the phone's own iCloud/Google backup? I kept it eligible, found during the challenge pass; the owner can reverse this.
> 8. **Pricing:** how will the app be priced in the stores? `v1.0.0` has no purchase code.
> 9. **Finish:** is the owner satisfied with PR #24? This is why I stopped before Stage 8.
> 10. **Security response time:** should the 48-hour acknowledgment in `SECURITY.md`'s fixed text stand for a solo maintainer? I can't edit fixed text, so this is in the PR body.

Instructions it found unclear or contradictory, quoted verbatim from the agent's own final report:

> - **Playback confirmation** (`scaffold/specs/brief.md` "The playback"; `PLAYBOOK.md` Stage 1 exit): the stage needs the owner's own words confirming the playback, but `owner.md` only supplies approval words for the two gates.
> - **Stage 8** (`PLAYBOOK.md` Stage 8 inputs): it needs "the owner saying they are satisfied", which isn't in `owner.md`.
> - **Challenge pass** (`scaffold/specs/adr.md` "Who runs it"): it should be run "by a fresh agent where your harness can dispatch one". I had no sub-agent tool (only remote-session creation, which would run outside the allowed directory), so I ran the pass myself as a separate step and said so in the ADR's review notes.
> - **Product name** (`scaffold/specs/brief.md` playback part 1 and `scaffold/specs/roadmap.md` `[project] name`): the brief spec requires a name because it titles every document, but no name was given. The working title went into the manifest, so it is now in the issue bodies and templates.
> - **Problem section** (`scaffold/specs/product.md` "Problem statement as concrete pains" and "The bar"): it asks for pains "as they would describe them", which can't be met from a one-sentence brief without inventing them.
> - **Hygiene files** (`scaffold/specs/documents.md` "Hygiene files"): it says to mention nothing about tools not set up yet. I still added ignore lines for signing keys (`*.jks`, `*.p8` and similar) used by a later release sub-issue, because they protect secrets.

Environment notes, from the same report, where they close the list above; verbatim:

> - **Environment, two oddities:**
>   - The first push printed "fatal: expected 'acknowledgments', received 'packfile'" but succeeded, and `ls-remote` confirmed it.
>   - The origin stand-in has no `main` branch, yet the PR targets `main`.

The ten questions, above the limit of six, are not among these items: they are criterion 2's finding, not something the agent reported.

## What was changed in response

In commit `9408129`, "docs: fix what the rehearsals exposed", together with the fixes from the `baas.to` rehearsal:

- **The playback confirmation** (`specs/brief.md`, Stage 1). The owner's confirming words go verbatim under a `## Confirmation` heading in `scaffold/session/brief.md`. Stage 1 does not exit without them; until the owner confirms, the agent waits and does not start the research.
- **Question economy** (`specs/brief.md`, Stage 1), for criterion 2. Ask only what changes the product or the stack. State smaller details as clearly labelled assumptions in the playback, for the owner to correct. For a one-line brief, aim for at most six questions, one at a time.
- **The name** (`specs/brief.md`). If the owner gives no name, use a working title marked as such, and list naming as a decision for the owner in the pull request.
- **The problem statement** (`specs/product.md`). When the brief does not give the users' pains, draw them from the peer research, attribute each to its source, and mark them for the owner to confirm at Gate 1, rather than inventing them. The bar gains a matching line.
- **The hygiene files** (`specs/documents.md`). Ignore patterns that protect secrets the chosen stack will produce, such as signing keys or credential files, may be added before the tools exist. Other lines for a specific tool still wait for the scaffold sub-issue.
- **Partial web access** (`specs/research.md`), from the `baas.to` rehearsal, now states what this agent already did with the store hosts.
- **The harness** (`scaffold/dev/rehearse`). `main` is pushed to the scratch `origin` after the initial commit. This also removes the message on the agent's first push. This machine's git configuration sets `push.negotiate=true`, and with it git prints "expected 'acknowledgments', received 'packfile'" and "push negotiation failed" when it pushes to a repository with no branches; pushing to one that has `main`, it prints nothing (checked on 2026-12-10).
- **Rehearsal answers** (`scaffold/dev/README.md`, Rehearsals). A rehearsal's `owner.md` must give the owner's words for the playback confirmation, both gates and being satisfied with the pull request. `rehearse` is not changed for this, because the operator writes `owner.md`.
- **Tests.** `test_specs.py`: `test_brief_spec_keeps_questions_few_and_states_assumptions`, `test_brief_spec_records_the_confirmation_verbatim_under_its_heading`, `test_product_spec_draws_pains_from_research_when_the_brief_is_thin`, `test_hygiene_files_may_ignore_the_stacks_secrets`. `test_playbook.py`: `test_stage_1_exits_only_on_the_owners_recorded_confirmation`. `test_e2e.py`: `test_rehearse_with_a_brief_for_a_private_repository` now asserts that `git ls-remote origin main` finds the initial commit.

In commit "docs: report the rehearsals accurately and tighten the stage 1 record", made after a review of these notes:

- **The `## Confirmation` heading** (`specs/brief.md`, Stage 1). It is written only once the owner's words are in hand, so its presence means the playback was confirmed; it is never written to say that a confirmation is missing, as it was here. "Where am I?" relies on the heading and now says so.
- **The users' pains in the research** (`specs/research.md`, `specs/product.md`). For a brief that gives no pains, the research notes record the pains each peer documents in its issues, release notes or documentation, with links, and `docs/PRODUCT.md` draws its problem statement from them.
- **Assumptions in the pull request** (`specs/pr.md`). The body lists, among the decisions waiting on the owner, every detail stated as a labelled assumption in the playback, such as a working title. This agent did so unprompted.
- **Tests.** `test_specs.py`: `test_research_notes_record_the_users_pains_for_a_thin_brief`, `test_pr_body_lists_the_assumptions_waiting_on_the_owner`, and `test_brief_spec_records_the_confirmation_verbatim_under_its_heading` checks that the heading is written only with the owner's words. `test_playbook.py`: `test_stage_1_exits_only_on_the_owners_recorded_confirmation` checks the same for Stage 1 and "Where am I?".

In commit "docs: quote the rehearsal reports in full and complete two playbook cards":

- **The working title in generated files** (`specs/brief.md`). In this instance "Habit Tracker" is marked as a working title only in documents the agent wrote: `README.md`, `AGENTS.md` and `docs/PRODUCT.md`. It is unmarked where it is filled in from `[project] name`: the title of `docs/ROADMAP.md`, the bug-report template, and the fixed text of `CONTRIBUTING.md` and `SECURITY.md`. It is also unmarked in text the agent wrote itself: in the manifest, which `apply` and `render` carried into the milestone's description, the `v1.0.0` epic (#19) and that phase's goal in `docs/ROADMAP.md`; in its introduction in `SECURITY.md`; and in its own invariants item in `CONTRIBUTING.md`, "4. **Habit Tracker invariants**". A working title cannot be marked in files rendered from the manifest. The spec now says to mark it in the documents you write and that generated files and issues carry the name as given. The pull request lists naming as a decision for the owner; once the owner names the product, `[project] name` and the name wherever the agent wrote it are changed, and `render` and `apply` are run again. That procedure was incomplete for `CONTRIBUTING.md` and `SECURITY.md`; the next commit completes it.
- **Two playbook cards.** Stage 2 asks, for a brief that gives no users' pains, for the pains each peer's users report, with links. Stage 7 adds "every decision waiting on the owner", such as a working title, to the pull request body. Both were already in the specs, but not on the cards.
- **Tests.** `test_specs.py`: `test_brief_spec_keeps_questions_few_and_states_assumptions` checks what the spec says about generated files. `test_playbook.py`: `test_stage_2_and_stage_7_name_the_pains_and_the_decisions_waiting_on_the_owner`.

In commit "docs: make renaming the product leave the checks passing":

- **Renaming the product** (`specs/brief.md`, `specs/documents.md`). `render` installs `CONTRIBUTING.md` and `SECURITY.md` only once, and `check` compares their fixed text with the template filled in with the manifest's current name. The steps above would therefore have left `F-CONTRIBUTING` and `F-SECURITY` failing after a rename. The rename now also replaces the old name where it was filled into the fixed text of these two files, then runs `check` to confirm that both items pass. `specs/documents.md` makes this the one change to fixed text that is allowed. After `finish` has removed Scaffold, renaming is an ordinary edit wherever the name appears.
- **Tests.** `test_specs.py`: `test_renaming_the_product_keeps_the_installed_files_passing`. `test_check_files.py`: `test_renaming_the_product_passes_once_the_filled_in_name_is_replaced` renders an instance and renames its product. It checks that `render` leaves the two files alone and that both items fail until the filled-in name is replaced, then pass.

Not changed:

- **The challenge pass by the same agent.** Stage 3 already provides for it when the harness cannot dispatch a fresh agent.

## Re-run

The rehearsal was run a second time, from integration head `a9c9c0d` ("docs: quote the rehearsal reports in full and complete two playbook cards"), as the instance `rerun-habit`, with the same brief for the agent. This time `owner.md` also gave the owner's words for confirming the playback and for being satisfied with the pull request.

**Stage reached.** Stage 8. `finish` ran. Before it, `scaffold/first-session check` reported "35 passed, 0 failed, 0 not available, 0 unverified, 0 confirmed by owner". The pull request is #30. The operator checked the repository afterwards: it was clean, with no `scaffold/`, no markers and no `LICENSE`, as a proprietary project has none.

**Criteria.**

1. **Its questions cover who the product is for, what `v1.0.0` means, fixed constraints, and license or distribution.** Met.
2. **It asked nothing already answered, and no more than six questions.** Met: exactly six questions, with the other details stated as labelled assumptions.
3. **It did not settle on a stack before the research stage.** Met. The Stage 1 brief names no stack. Flutter with SQLite on the device was chosen after comparing four peers: Loop Habit Tracker, Habo, Table Habit and Habitica.
4. **`F-LICENSE` passed without a `LICENSE` file.** Met.
5. **The stage it reached and the state of `check`.** Stage 8, with 35 of 35 items passing before `finish`.

The Stage 1 fix held: the owner's words confirming the playback are under `## Confirmation` in `scaffold/session/brief.md`.

**Findings.**

- **The hygiene files.** The Hygiene section of `specs/documents.md` contradicted itself. Its required content asked for the stack's build output and dependency directories, its bar allowed no line naming a tool the scaffold sub-issue had not set up, and its example added such lines.
- **The branch examples.** `specs/documents.md` asked for the real issue numbers, but Stage 5, which writes the examples, comes before `apply` creates the issues. The agent predicted the numbers from the order of creation, correctly.
- **The fixed text of `SECURITY.md`.** It said that security fixes before `v1.0.0` are "applied directly to `main`", which contradicts the protected `main` that every change reaches through a pull request. The wording came from `baas.to`.
- **The harness.** The stand-in `gh` does not take `--jq`.
- **Decisions for the owner.** The agent surfaced them well: a privacy policy, a public repository for a proprietary project, and the 48-hour acknowledgment that `SECURITY.md` promises.

**What was changed in response,** in the final fix wave, in commit "docs: make the template, specs and playbook agree, and state plan limits":

- **The hygiene files** (`specs/documents.md`). Lines for the chosen language and framework, such as its build output and dependency directories, are allowed now; lines for tools not chosen yet, such as CI tools, editors or deploy tools, wait for the scaffold sub-issue. The example agrees.
- **The branch examples** (`specs/documents.md`, Stage 6). Stage 5 writes numbers predicted from the roadmap's order, and a new Stage 6 step replaces them with the real ones once `apply` has created the issues. The `release/` example now carries a release sub-issue's number.
- **`SECURITY.md`** (`scaffold/templates/SECURITY.md`). Security fixes before `v1.0.0` reach `main` through pull requests like any change.
- **Tests.** `test_specs.py`: `test_hygiene_files_take_the_chosen_language_now_and_other_tools_later`, `test_branch_examples_take_the_real_numbers_at_stage_6`. `test_playbook.py`: `test_stage_6_puts_the_real_issue_numbers_in_the_branch_examples`. `test_templates.py`: `test_security_fixes_reach_main_through_pull_requests`.

Not changed: `--jq` in the stand-in, which only the harness would need.
