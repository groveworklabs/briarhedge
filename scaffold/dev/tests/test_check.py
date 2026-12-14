import contextlib
import io
import os
import re
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from dev.tests.helpers import REPO, AppliedInstance, client
from firstsession.check import Result, Status, blocking, exit_code, run
from firstsession.cli import main
from firstsession.deliverables import DELIVERABLES
from firstsession.github import GitHub
from firstsession.report import markdown, summary, text
from firstsession.state import Approval, load_approvals, save_approvals

_ROW = re.compile(r"(?m)^\| (?:" + "|".join(re.escape(s.value) for s in Status) + r") \|")


def no_step_summary():
    """The environment without GITHUB_STEP_SUMMARY, so that a run on GitHub Actions writes no job summary."""
    return unittest.mock.patch.dict(os.environ, {k: v for k, v in os.environ.items() if k != "GITHUB_STEP_SUMMARY"}, clear=True)


def quiet():
    """Captures stdout and stderr, for calls whose output the test does not look at."""
    stack = contextlib.ExitStack()
    stack.enter_context(contextlib.redirect_stdout(io.StringIO())); stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
    return stack


def gh_missing(argv, stdin):
    raise FileNotFoundError("gh")


class Check(AppliedInstance, unittest.TestCase):
    def test_one_result_per_deliverable_in_order(self):
        self.assertEqual([r.id for r in run(self.p, client(self.fake))], [d.id for d in DELIVERABLES])

    def test_gates(self):
        ids = {r.id: r.status for r in run(self.p, client(self.fake))}
        self.assertEqual((ids["P-GATE-1"], ids["P-GATE-2"]), (Status.FAIL, Status.PASS))

    def test_confirmation_upgrades_only_unverified(self):
        self.fake.refuse |= {("GET", "vulnerability-alerts"), ("GET", "labels")}; self.fake.rulesets.clear()
        with quiet():
            main(["record", "confirm", "G-DEPENDABOT-ALERTS", "--text", "It is on."], paths=self.p)
            main(["record", "confirm", "G-RULESET", "--text", "Trust me."], paths=self.p)
            self.assertEqual(main(["record", "confirm", "G-LABELS", "--text", "Trust me."], paths=self.p), 2)
        a = load_approvals(self.p); a.confirmations["G-LABELS"] = Approval("Edited in.", "octo", "2026-12-09T00:00:00Z"); save_approvals(self.p, a)
        ids = {r.id: r for r in run(self.p, client(self.fake))}
        self.assertEqual(ids["G-DEPENDABOT-ALERTS"].status, Status.CONFIRMED)
        self.assertIn("It is on.", ids["G-DEPENDABOT-ALERTS"].detail)
        self.assertEqual(ids["G-RULESET"].status, Status.FAIL)          # a failure is never confirmed
        self.assertEqual(ids["G-LABELS"].status, Status.UNVERIFIED)     # only settings are confirmed

    def test_an_invalid_manifest_is_reported_as_missing_or_invalid(self):
        self.p.manifest.write_text(self.p.manifest.read_text().replace('name = "devops"', 'name = "DevOps"', 1))
        results = {r.id: r for r in run(self.p, client(self.fake))}
        said = "the roadmap manifest is missing or invalid; run scaffold/first-session plan to see why"
        for id in ("F-ROADMAP", "F-CONTRIBUTING", "F-CODEOWNERS", "G-LABELS", "G-EPICS", "G-RULESET"):
            self.assertEqual((results[id].status, results[id].detail), (Status.FAIL, said), id)

    def test_exit_code_and_blocking(self):
        r = [Result("F-README", Status.PASS, ""), Result("G-RULESET", Status.UNVERIFIED, "x"), Result("G-PR", Status.NOT_AVAILABLE, "y")]
        self.assertEqual((exit_code(r), [b.id for b in blocking(r)]), (0, ["G-RULESET"]))
        self.assertEqual(exit_code(r + [Result("F-ADR", Status.FAIL, "z")]), 1)

    def test_summary_and_reports(self):
        r = [Result("F-README", Status.PASS, ""), Result("F-ADR", Status.FAIL, "no section: review"),
             Result("G-RULESET", Status.UNVERIFIED, "x"), Result("G-LABELS", Status.CONFIRMED, 'octo: "ok"')]
        self.assertEqual(summary(r), "1 passed, 1 failed, 0 not available, 1 unverified, 1 confirmed by owner")
        t = text(r, REPO); self.assertIn("Stack decision (ADR-0001) — no section: review", t); self.assertIn("Summary: 1 passed", t)
        self.assertEqual(len(_ROW.findall(markdown(r, REPO))), 4)          # one table row per result

    def test_cli_check(self):
        with tempfile.TemporaryDirectory() as d:
            step = Path(d) / "summary.md"
            with unittest.mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(step)}), contextlib.redirect_stdout(io.StringIO()) as out:
                code = main(["check", "--pr", "6"], paths=self.p, runner=self.fake.runner)
            self.assertEqual(code, 1); self.assertIn("P-GATE-1", out.getvalue())
            self.assertIn("### First-session readiness", step.read_text())

    def test_gh_missing(self):
        results = {r.id: r for r in run(self.p, GitHub("octo", "demo", gh_missing)) if r.id.startswith("G-")}
        self.assertEqual(list(results), [d.id for d in DELIVERABLES if d.group == "github"])
        pr = results.pop("G-PR")                                         # no pull request is recorded: a local verdict
        self.assertEqual((pr.status, pr.detail), (Status.FAIL, "no docs pull request recorded; open it, then run: scaffold/first-session record pr <number>"))
        for r in results.values():
            self.assertEqual(r.status, Status.UNVERIFIED, r.id); self.assertIn("GitHub could not be reached", r.detail)
        with no_step_summary(), quiet():
            self.assertEqual(main(["check"], paths=self.p, runner=gh_missing), 1)

    def test_cli_markdown_format(self):
        with no_step_summary(), contextlib.redirect_stdout(io.StringIO()) as out:
            main(["check", "--format", "markdown", "--pr", "6"], paths=self.p, runner=self.fake.runner)
        self.assertTrue(out.getvalue().startswith("### First-session readiness\n"))
        self.assertEqual(len(_ROW.findall(out.getvalue())), len(DELIVERABLES))


if __name__ == "__main__":
    unittest.main()
