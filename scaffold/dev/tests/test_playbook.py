import re
import unittest
from pathlib import Path

from firstsession.deliverables import by_id

PB = Path(__file__).resolve().parents[2] / "PLAYBOOK.md"


class Playbook(unittest.TestCase):
    def setUp(self): self.text = PB.read_text()

    def cards(self):
        parts = re.split(r"(?m)^## (Stage \d: .+)$", self.text)[1:]
        return {parts[i]: parts[i + 1].split("\n## ")[0] for i in range(0, len(parts), 2)}

    def test_is_short(self): self.assertLessEqual(len(self.text.splitlines()), 220)

    def test_nine_stage_cards_with_the_five_labels(self):
        cards = self.cards()
        self.assertEqual([c.split(":")[0] for c in cards], [f"Stage {n}" for n in range(9)])
        for name, body in cards.items():
            for label in ["**Inputs:**", "**Read:**", "**Do:**", "**Output:**", "**Exit:**"]:
                self.assertIn(label, body, name)

    def test_each_stage_reads_an_existing_spec(self):
        for ref in re.findall(r"`(specs/[a-z]+\.md)`", self.text):
            self.assertTrue((PB.parent / ref).exists(), ref)
        self.assertEqual(len(set(re.findall(r"`specs/([a-z]+)\.md`", self.text))), 8)

    def section(self, heading):
        return self.text.split(f"## {heading}\n")[1].split("\n## ")[0]

    def test_every_command_is_named(self):
        for cmd in ["init", "plan", "apply", "render", "check", "finish", "record gate 1", "record gate 2",
                    "record confirm", "record unavailable", "record pr"]:
            self.assertIn(f"scaffold/first-session {cmd}", self.text, cmd)

    def test_what_github_does_not_offer_is_recorded_as_not_available(self):
        text = " ".join(self.section("When a feature is not available").split())
        for phrase in ["rulesets", "GitHub Free", "scaffold/first-session record unavailable <ID> --text",
                       "private repository", "upgrade", "make the repository public", "`F-CODEQL`",
                       "`G-SECRET-SCANNING` and `G-PUSH-PROTECTION`", "never for a refusal of your own credential"]:
            self.assertIn(phrase, text)
        refused = " ".join(self.section("When a step is refused").split())
        self.assertIn('If any `G-` item is unverified with "GitHub could not be reached"', refused)
        self.assertIn("When a feature is not available", refused)

    def test_a_codeql_workflow_waiting_for_removal_resumes_at_stage_6(self):
        resume = self.section("Where am I?")
        self.assertIn('| `F-CODEQL` failing with "remove it, code scanning cannot run here" | Stage 6, step 6 |', resume)
        self.assertLess(resume.index("`F-CODEQL` failing"), resume.index("any other `F-` item"))
        stage_6 = self.cards()["Stage 6: GitHub setup"]
        self.assertIn("6. Last, and only if code scanning is not available, remove `codeql.yml`", stage_6)
        exit_text = " ".join(stage_6.split("**Exit:**")[1].split())
        self.assertIn("except deleting `codeql.yml`", exit_text)

    def test_stage_6_puts_the_real_issue_numbers_in_the_branch_examples(self):
        stage_6 = " ".join(self.cards()["Stage 6: GitHub setup"].split())
        for phrase in ["branch examples in `CONTRIBUTING.md`", "real issue numbers", "`docs/ROADMAP.md`"]:
            self.assertIn(phrase, stage_6)

    def test_stage_5_keeps_fixed_text_apart_from_the_rename_exception(self):
        self.assertIn("apart from the rename exception", self.cards()["Stage 5: Documents"])

    def test_stage_7_opens_with_a_draft_body_then_sets_the_final_one(self):
        stage_7 = " ".join(self.cards()["Stage 7: Docs PR"].split())
        self.assertIn("with a draft body", stage_7)
        self.assertLess(stage_7.index("record pr <number>"), stage_7.index("Then write the body"))

    def test_rules_are_present(self):
        for phrase in ["product code", "never approve or merge", "could not verify", "weaken"]:
            self.assertIn(phrase, self.text.lower())

    def test_stage_1_exits_only_on_the_owners_recorded_confirmation(self):
        card = self.cards()["Stage 1: Brief"]
        do, exit_text = card.split("**Do:**")[1].split("**Output:**")[0], card.split("**Exit:**")[1]
        for phrase in ["verbatim", "`## Confirmation`", "`scaffold/session/brief.md`", "Only once you have the owner's words"]:
            self.assertIn(phrase, do)
        for phrase in ["`## Confirmation`", "wait"]:
            self.assertIn(phrase, exit_text)
        resume = self.text.split("## Where am I?")[1].split("\n## ")[0]
        for phrase in ["`## Confirmation` heading", "written only with the owner's words"]:
            self.assertIn(phrase, resume)

    def test_stage_2_and_stage_7_name_the_pains_and_the_decisions_waiting_on_the_owner(self):
        cards = self.cards()
        for phrase in ["pains its users report", "issues, release notes or documentation"]:
            self.assertIn(phrase, cards["Stage 2: Research"])
        self.assertIn("every decision waiting on the owner", cards["Stage 7: Docs PR"])

    def test_exit_conditions_name_real_items(self):
        for id in re.findall(r"`([PFG]-[A-Z0-9-]+)`", self.text):
            by_id(id)


class Readmes(unittest.TestCase):
    def test_scaffold_readme(self):
        text = (PB.parents[1] / "README.md").read_text()
        self.assertTrue(text.startswith("<!-- scaffold:template-readme -->\n"))
        for part in ["## Use it", "## What the first session delivers", "## Requirements", "## What it will not do",
                     "## Working on Scaffold itself", "scaffold/DELIVERABLES.md", "Python 3.11"]:
            self.assertIn(part, text)

    def test_scaffold_readme_states_its_status_checkpoints_and_plan_limits(self):
        text = " ".join((PB.parents[1] / "README.md").read_text().split())
        self.assertIn("**Status:** rehearsed against a fake GitHub, and not yet run against live GitHub.", text)
        self.assertIn("before opening the pull request", text); self.assertNotIn("before opening it", text)
        for checkpoint in ["confirm its playback of your brief", "approve the direction (Gate 1)",
                           "approve the roadmap (Gate 2)", "satisfied with the pull request"]:
            self.assertIn(checkpoint, text)
        requirements = text.split("## Requirements")[1].split("## ")[0]
        for phrase in ["private repository", "GitHub Free", "rulesets", "secret scanning", "code scanning",
                       "not available", "`SECURITY.md`"]:
            self.assertIn(phrase, requirements)

    def test_dev_readme_lists_what_live_github_has_not_confirmed_and_the_known_limits(self):
        text = (PB.parent / "dev/README.md").read_text()
        unverified = " ".join(text.split("## Not yet verified against live GitHub\n")[1].split("\n## ")[0].split())
        for phrase in ["protect-main.json", "squash_merge_commit_message=COMMIT_MESSAGES", "sub-issue endpoints",
                       "already has a parent", "`replace_parent: true`", "colours exactly as sent",
                       "secondary rate limit", "`new_name`", "Rulesets on a private repository", "\"upgrade\"",
                       "Code scanning", "`GITHUB_TOKEN`", "The workflows in an instance",
                       "all four workflows ran"]:
            self.assertIn(phrase, unverified)
        limits = " ".join(text.split("## Known limitations\n")[1].split("\n## ")[0].split())
        for phrase in ["Organisation-owned repositories", "`* @<org>`", "`/security/advisories/new`",
                       "private repository", "Dependabot", "until the docs pull request is merged",
                       "`scaffold/templates/shipped.sha256`"]:
            self.assertIn(phrase, limits)

    def test_rehearsal_notes_record_their_re_runs(self):
        notes = {"2026-12-09-baas-seed.md": ["rerun-baas", "#33", "Convoy, Formance Payments, Svix and Hyperswitch"],
                 "2026-12-09-one-line-prompt.md": ["rerun-habit", "#30", "exactly six questions"]}
        for name, facts in notes.items():
            rerun = " ".join((PB.parent / "dev/rehearsals" / name).read_text().split("\n## Re-run\n")[1].split())
            self.assertNotIn("Pending", rerun, name)
            for phrase in ["`a9c9c0d`", "Stage 8", "35 passed, 0 failed, 0 not available, 0 unverified, 0 confirmed",
                           "`## Confirmation`", *facts]:
                self.assertIn(phrase, rerun, name)
        readme = " ".join((PB.parent / "dev/README.md").read_text().split())
        self.assertNotIn("four rehearsals", readme)
        self.assertIn("both re-runs reached `finish`", readme)

    def test_the_design_records_the_rulings_and_the_plan_defers_to_it(self):
        design = " ".join((PB.parent / "dev/specs/2026-12-09-first-session-design.md").read_text().split())
        for phrase in ["fast-forward", "-f sha=<head>", "the rename exception", "`replace_parent: true`",
                       "record unavailable <ID>", "Only the seven repository settings can",
                       "`github.event.pull_request.base.repo.is_template`", "pull requests to `main` only",
                       "the `Protect main` ruleset, secret scanning with push protection, and code scanning",
                       "a ruleset or merge setting that is there and readable but set up wrong fails"]:
            self.assertIn(phrase, design)
        plan = (PB.parent / "dev/plans/2026-12-09-first-session.md").read_text().split("\n## ")[0]
        self.assertIn("rulings made while executing this plan changed some details", plan)
        self.assertIn("is the current reference", plan)


if __name__ == "__main__":
    unittest.main()
