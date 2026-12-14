import json
import tempfile
import unittest
from pathlib import Path

from dev.fake_github import RULESETS_NEED_A_PLAN, FakeGitHub
from dev.tests.helpers import client, fixture_manifest, make_instance
from firstsession.apply import Action, ApplyError, reconcile_settings
from firstsession.desired import MERGE_SETTINGS
from firstsession.state import RepoIdentity


def answer(fake, method, prefix, status, message):
    """Make the fake answer `method` requests whose path starts with `prefix` with (status, {"message": message})."""
    handle = fake.handle
    fake.handle = lambda m, p, b: (status, {"message": message}) if m == method and p.startswith(prefix) else handle(m, p, b)


def add_github_extras(fake):
    """Fields GitHub may return that the tool does not send, with the rules in another order."""
    r = fake.rulesets[1]
    r.update({"source_type": "Repository", "source": "octo/demo"})
    for rule in r["rules"]:
        if rule["type"] == "pull_request":
            rule["parameters"].update({"allowed_merge_methods": ["squash"], "required_reviewers": [],
                                       "require_extra_approval_for_unattributed_changes": False})
        if rule["type"] == "required_status_checks":
            rule["parameters"]["do_not_enforce_on_create"] = False
            for check in rule["parameters"]["required_status_checks"]:
                check["integration_id"] = 15368
            rule["parameters"]["required_status_checks"].reverse()
    r["rules"].reverse()


def rule(fake, kind):
    return next(r for r in fake.rulesets[1]["rules"] if r["type"] == kind)


def writes(fake): return [(m, p) for m, p, b in fake.calls if m != "GET"]


class ApplySettings(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.p = make_instance(Path(self.tmp.name))
        self.repo = RepoIdentity("octo", "demo", False, "main"); self.m = fixture_manifest()
    def tearDown(self): self.tmp.cleanup()
    def go(self, fake, dry_run=False):
        return reconcile_settings(client(fake), self.m, self.repo, self.p, dry_run=dry_run)

    def test_everything_is_set_on_a_public_repo(self):
        fake = FakeGitHub(); out = self.go(fake)
        self.assertEqual(out.refusals, [])
        self.assertEqual(fake.rulesets[1]["name"], "Protect main")
        self.assertEqual(json.loads(self.p.ruleset_out.read_text())["name"], "Protect main")
        s = fake.handle("GET", "", None)[1]
        self.assertEqual({k: s[k] for k in MERGE_SETTINGS}, MERGE_SETTINGS)
        self.assertEqual(s["security_and_analysis"]["secret_scanning_push_protection"]["status"], "enabled")
        self.assertEqual(s["security_and_analysis"]["dependabot_security_updates"]["status"], "enabled")
        self.assertEqual(fake.handle("GET", "vulnerability-alerts", None)[0], 204)
        self.assertTrue(fake.handle("GET", "private-vulnerability-reporting", None)[1]["enabled"])

    def test_second_run_writes_nothing(self):
        fake = FakeGitHub(); self.go(fake); fake.calls.clear(); out = self.go(fake)
        self.assertEqual(([c for c in fake.calls if c[0] != "GET"], out.actions), ([], []))

    def test_changed_ruleset_is_put_back(self):
        fake = FakeGitHub(); self.go(fake); fake.rulesets[1]["enforcement"] = "disabled"; fake.calls.clear(); self.go(fake)
        self.assertIn(("PUT", "rulesets/1"), [(m, p) for m, p, b in fake.calls])

    def test_refused_steps_continue_with_owner_instructions(self):
        fake = FakeGitHub(); fake.refuse |= {("POST", "rulesets"), ("PUT", "vulnerability-alerts")}
        out = self.go(fake)
        self.assertEqual([r.item for r in out.refusals], ["G-RULESET", "G-DEPENDABOT-ALERTS", "G-DEPENDABOT-UPDATES"])
        self.assertEqual(out.refusals[0].command,
                         "gh api -X POST repos/octo/demo/rulesets --input scaffold/session/protect-main.json")
        self.assertTrue(fake.handle("GET", "private-vulnerability-reporting", None)[1]["enabled"])

    def test_refused_ruleset_update_gives_the_update_command(self):
        fake = FakeGitHub(); self.go(fake); fake.rulesets[1]["enforcement"] = "disabled"
        fake.refuse.add(("PUT", "rulesets/")); out = self.go(fake)
        self.assertEqual([(r.item, r.command, r.ui) for r in out.refusals], [(
            "G-RULESET",
            "gh api -X PUT repos/octo/demo/rulesets/1 --input scaffold/session/protect-main.json",
            "Settings → Rules → Rulesets → Protect main: change it to match scaffold/session/protect-main.json")])

    def test_fields_github_adds_are_ignored(self):
        fake = FakeGitHub(); self.go(fake); add_github_extras(fake); fake.calls.clear(); out = self.go(fake)
        self.assertEqual((writes(fake), out.actions), ([], []))

    def test_a_changed_value_we_send_is_put_back_despite_the_extras(self):
        def fewer_approvals(fake): rule(fake, "pull_request")["parameters"]["required_approving_review_count"] = 1
        def no_secret_scan(fake):
            checks = rule(fake, "required_status_checks")["parameters"]["required_status_checks"]
            checks[:] = [c for c in checks if c["context"] != "Secret scan"]
        for change in (fewer_approvals, no_secret_scan):
            with self.subTest(change.__name__):
                fake = FakeGitHub(); self.go(fake); add_github_extras(fake); change(fake); fake.calls.clear()
                out = self.go(fake)
                self.assertEqual(writes(fake), [("PUT", "rulesets/1")])
                self.assertEqual(out.actions, [Action("update", 'ruleset "Protect main"')])

    def test_security_updates_wait_for_refused_alerts(self):
        fake = FakeGitHub(); fake.refuse.add(("PUT", "vulnerability-alerts")); out = self.go(fake)
        self.assertNotIn(("PUT", "automated-security-fixes"), writes(fake))
        self.assertEqual([r.item for r in out.refusals], ["G-DEPENDABOT-ALERTS", "G-DEPENDABOT-UPDATES"])
        self.assertEqual(out.refusals[1].command, "gh api -X PUT repos/octo/demo/automated-security-fixes")
        self.assertEqual(out.refusals[1].ui, "Settings → Advanced Security: enable Dependabot security updates")
        self.assertTrue(fake.handle("GET", "private-vulnerability-reporting", None)[1]["enabled"])

    def test_private_repo_without_paid_features(self):
        fake = FakeGitHub(private=True); self.repo = RepoIdentity("octo", "demo", True, "main"); out = self.go(fake)
        self.assertEqual(sorted(out.unavailable), ["F-CODEQL", "G-PUSH-PROTECTION", "G-RULESET", "G-SECRET-SCANNING",
                                                   "G-VULN-REPORTING"])
        self.assertEqual(out.unavailable["G-SECRET-SCANNING"], "Secret scanning is not available for this repository.")
        self.assertEqual(out.unavailable["G-RULESET"], RULESETS_NEED_A_PLAN)
        self.assertEqual(out.refusals, []); self.assertIn(("POST", "rulesets"), writes(fake))

    def test_a_ruleset_declined_for_the_plan_is_not_available_only_on_a_private_repo(self):
        upgrade, public = "Upgrade to a paid plan to use rulesets.", "Make this repository PUBLIC to enable this feature."
        cases = [(True, "POST", 403, upgrade, True), (True, "POST", 422, public, True), (True, "PUT", 403, upgrade, True),
                 (True, "POST", 403, "Resource not accessible by integration", False),
                 (True, "POST", 422, "Validation Failed", False), (False, "POST", 403, upgrade, False)]
        for private, method, status, message, unavailable in cases:
            with self.subTest(private=private, method=method, status=status, message=message):
                fake = FakeGitHub(private=private, paid_plan=True, paid_security=True)
                self.repo = RepoIdentity("octo", "demo", private, "main")
                if method == "PUT":
                    self.go(fake); fake.rulesets[1]["enforcement"] = "disabled"
                answer(fake, method, "rulesets", status, message)
                if not unavailable and status == 422:
                    with self.assertRaisesRegex(ApplyError, "Validation Failed"):
                        self.go(fake)
                    continue
                out = self.go(fake)
                self.assertEqual(out.unavailable.get("G-RULESET"), message if unavailable else None)
                self.assertEqual([r.item for r in out.refusals], [] if unavailable else ["G-RULESET"])

    def test_a_refused_code_scanning_probe_is_handed_to_the_owner(self):
        fake = FakeGitHub(private=True, paid_plan=True); fake.refuse.add(("GET", "code-scanning"))
        self.repo = RepoIdentity("octo", "demo", True, "main"); out = self.go(fake)
        self.assertNotIn("F-CODEQL", out.unavailable)
        [refusal] = [r for r in out.refusals if r.item == "F-CODEQL"]
        self.assertEqual(refusal.command, "gh api repos/octo/demo/code-scanning/alerts")
        self.assertIn("HTTP 403: Resource not accessible by integration", refusal.what)
        for phrase in ("whether code scanning is available",
                       'scaffold/first-session record unavailable F-CODEQL --text "<GitHub\'s message>"',
                       ".github/workflows/codeql.yml"):
            self.assertIn(phrase, refusal.what)
        self.assertEqual(self.go(FakeGitHub(paid_plan=True, paid_security=True, private=True)).refusals, [])

    def test_dry_run_writes_only_the_ruleset_file(self):
        fake = FakeGitHub(); out = self.go(fake, dry_run=True)
        self.assertEqual([c for c in fake.calls if c[0] != "GET"], [])
        self.assertTrue(self.p.ruleset_out.exists())
        self.assertIn(("create", 'ruleset "Protect main"'), [(a.kind, a.target) for a in out.actions])


if __name__ == "__main__":
    unittest.main()
