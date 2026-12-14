import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from dev.fake_github import RULESETS_NEED_A_PLAN, FakeGitHub
from dev.tests.helpers import FIXTURES, make_instance
from firstsession.cli import main
from firstsession.state import RepoIdentity, load_lock, load_unavailable, save_repo, save_unavailable


class CliApply(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.p = make_instance(Path(self.tmp.name))
        shutil.copy(FIXTURES / "manifest.toml", self.p.manifest)
        (self.p.root / "docs/adr").mkdir(parents=True); (self.p.root / "docs/adr/0001-stack.md").write_text("x")
        quiet = contextlib.ExitStack(); self.addCleanup(quiet.close)
        quiet.enter_context(contextlib.redirect_stdout(io.StringIO()))
        quiet.enter_context(contextlib.redirect_stderr(io.StringIO()))

    def test_plan_prints_and_writes_nothing(self):
        fake = FakeGitHub()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["plan"], paths=self.p, runner=fake.runner), 0)
        self.assertIn('create  issue "[v0.1.0] Foundation"', out.getvalue())
        self.assertEqual(out.getvalue().splitlines()[0], "Repository: octo/demo")
        self.assertEqual(out.getvalue().splitlines()[-1], "Nothing is written to GitHub by plan.")
        self.assertEqual([c for c in fake.calls if c[0] != "GET"], [])

    def test_apply_names_the_repository_first(self):
        main(["record", "gate", "2", "--text", "ok"], paths=self.p)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["apply"], paths=self.p, runner=FakeGitHub().runner), 0)
        self.assertEqual(out.getvalue().splitlines()[0], "Repository: octo/demo")

    def test_apply_needs_gate_2(self):
        fake = FakeGitHub()
        self.assertEqual(main(["apply"], paths=self.p, runner=fake.runner), 2); self.assertEqual(fake.calls, [])

    def test_apply_needs_the_adr(self):
        main(["record", "gate", "2", "--text", "ok"], paths=self.p)
        (self.p.root / "docs/adr/0001-stack.md").unlink()
        self.assertEqual(main(["apply"], paths=self.p, runner=FakeGitHub().runner), 2)

    def test_apply_saves_lock_and_unavailable(self):
        main(["record", "gate", "2", "--text", "ok"], paths=self.p)
        self.assertEqual(main(["apply"], paths=self.p, runner=FakeGitHub().runner), 0)
        self.assertEqual(load_lock(self.p).issues["release"].number, 5)
        self.assertEqual(json.loads(self.p.unavailable.read_text()), {})

    def test_apply_replaces_what_it_settles(self):
        main(["record", "gate", "2", "--text", "ok"], paths=self.p)
        stale = {"G-SECRET-SCANNING": "an earlier 422", "F-CODEQL": "an earlier 403", "G-RULESET": "an earlier decline"}
        save_unavailable(self.p, stale)
        self.assertEqual(main(["plan"], paths=self.p, runner=FakeGitHub().runner), 0)
        self.assertEqual(load_unavailable(self.p), stale)
        self.assertEqual(main(["apply"], paths=self.p, runner=FakeGitHub().runner), 0)
        self.assertEqual(load_unavailable(self.p), {})

    def test_apply_keeps_what_a_refusal_left_unsettled(self):
        main(["record", "gate", "2", "--text", "ok"], paths=self.p)
        refused = ("G-RULESET", "G-SECRET-SCANNING", "G-PUSH-PROTECTION", "G-DEPENDABOT-ALERTS", "G-DEPENDABOT-UPDATES")
        save_unavailable(self.p, {id: "quoted from GitHub" for id in refused + ("F-CODEQL",)})
        fake = FakeGitHub(); fake.refuse |= {("POST", "rulesets"), ("PATCH", ""), ("PUT", "vulnerability-alerts")}
        self.assertEqual(main(["apply"], paths=self.p, runner=fake.runner), 0)
        self.assertEqual(load_unavailable(self.p), {id: "quoted from GitHub" for id in refused})   # code scanning runs here

    def test_apply_on_a_private_repository_lists_what_github_declined(self):
        save_repo(self.p, RepoIdentity("octo", "demo", True, "main"))
        main(["record", "gate", "2", "--text", "ok"], paths=self.p)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["apply"], paths=self.p, runner=FakeGitHub(private=True).runner), 0)
        self.assertIn(f"\nNot available on this repository:\n- G-RULESET: {RULESETS_NEED_A_PLAN}\n", out.getvalue())
        self.assertNotIn("Needs the owner", out.getvalue())
        self.assertEqual(load_unavailable(self.p)["G-RULESET"], RULESETS_NEED_A_PLAN)

    def test_moving_a_sub_issue_to_another_phase_keeps_apply_working(self):
        main(["record", "gate", "2", "--text", "ok"], paths=self.p)
        fake = FakeGitHub(); self.assertEqual(main(["apply"], paths=self.p, runner=fake.runner), 0)
        text = self.p.manifest.read_text()
        start = text.index('[[phases.issues]]\nkey = "reserve"'); end = text.index("[[phases]]", start)
        block = text[start:end]
        self.p.manifest.write_text(text.replace(block, "").replace("[release]", block + "[release]"))
        for _ in range(2):
            self.assertEqual(main(["apply"], paths=self.p, runner=fake.runner), 0)
        self.assertEqual(fake.sub_issues, {1: [2], 4: [5, 3]})

    def test_apply_error_keeps_stored_unavailable(self):
        main(["record", "gate", "2", "--text", "ok"], paths=self.p)
        save_unavailable(self.p, {"G-SECRET-SCANNING": "an earlier 422"})
        fake = FakeGitHub(); fake.fail_after[("PUT", "vulnerability-alerts")] = 0
        self.assertEqual(main(["apply"], paths=self.p, runner=fake.runner), 1)
        self.assertEqual(load_unavailable(self.p), {"G-SECRET-SCANNING": "an earlier 422"})

    def test_invalid_manifest_lists_problems(self):
        self.p.manifest.write_text("[project]\n")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(["plan"], paths=self.p, runner=FakeGitHub().runner), 2)
        self.assertIn("milestone.description", err.getvalue())

    def test_gh_failure_exits_1(self):
        main(["record", "gate", "2", "--text", "ok"], paths=self.p)
        fake = FakeGitHub(); fake.fail_after[("POST", "issues")] = 1
        self.assertEqual(main(["apply"], paths=self.p, runner=fake.runner), 1)
        self.assertEqual(len(load_lock(self.p).issues), 1)


if __name__ == "__main__":
    unittest.main()
