import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from dev.tests.helpers import make_instance
from firstsession.apply import SETTINGS_ITEMS
from firstsession.cli import main
from firstsession.deliverables import CONFIRMABLE
from firstsession.state import (RepoIdentity, load_approvals, load_lock, load_unavailable, save_repo,
                                save_unavailable)


class Record(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.p = make_instance(Path(self.tmp.name))
        self.out, self.err = io.StringIO(), io.StringIO()
        self.quiet = contextlib.ExitStack()
        self.quiet.enter_context(contextlib.redirect_stdout(self.out))
        self.quiet.enter_context(contextlib.redirect_stderr(self.err))
    def tearDown(self): self.quiet.close(); self.tmp.cleanup()

    def test_gate_is_recorded_verbatim(self):
        self.assertEqual(main(["record", "gate", "2", "--text", "Approved, go ahead."], paths=self.p), 0)
        a = load_approvals(self.p).gates["2"]
        self.assertEqual((a.text, a.by), ("Approved, go ahead.", "octo")); self.assertRegex(a.at, r"^\d{4}-\d\d-\d\dT")

    def test_confirm_only_for_settings(self):
        for id in CONFIRMABLE:
            self.assertEqual(main(["record", "confirm", id, "--text", "It is on."], paths=self.p), 0)
        self.assertEqual(sorted(load_approvals(self.p).confirmations), sorted(CONFIRMABLE))
        for id in ["F-README", "G-NOPE", "G-LABELS", "G-EPICS", "G-PR"]:
            self.assertEqual(main(["record", "confirm", id, "--text", "fine"], paths=self.p), 2)
        self.assertNotIn("G-LABELS", load_approvals(self.p).confirmations)
        self.assertIn(", ".join(CONFIRMABLE), self.err.getvalue())

    def test_empty_text_is_refused(self):
        self.assertEqual(main(["record", "gate", "1", "--text", "  "], paths=self.p), 2)
        save_repo(self.p, RepoIdentity("octo", "demo", True, "main"))
        self.assertEqual(main(["record", "unavailable", "G-RULESET", "--text", " "], paths=self.p), 2)
        self.assertEqual(load_unavailable(self.p), {})

    def test_unavailable_only_on_a_private_repository(self):
        self.assertEqual(main(["record", "unavailable", "G-RULESET", "--text", "Upgrade to GitHub Pro"], paths=self.p), 2)
        self.assertIn("octo/demo is public", self.err.getvalue()); self.assertEqual(load_unavailable(self.p), {})

    def test_unavailable_only_for_the_settings_items_and_codeql(self):
        save_repo(self.p, RepoIdentity("octo", "demo", True, "main"))
        save_unavailable(self.p, {"G-VULN-REPORTING": "found by apply"})
        for id in SETTINGS_ITEMS:
            self.assertEqual(main(["record", "unavailable", id, "--text", f"GitHub said no to {id}."], paths=self.p), 0)
        self.assertEqual(load_unavailable(self.p), {id: f"GitHub said no to {id}." for id in SETTINGS_ITEMS})
        self.assertIn("Recorded F-CODEQL as not available", self.out.getvalue())
        for id in ["F-README", "G-NOPE", "G-LABELS", "G-EPICS", "G-PR", "P-GATE-1"]:
            self.assertEqual(main(["record", "unavailable", id, "--text", "no"], paths=self.p), 2)
        self.assertEqual(sorted(load_unavailable(self.p)), sorted(SETTINGS_ITEMS))
        self.assertIn(", ".join(SETTINGS_ITEMS), self.err.getvalue())

    def test_pr_number(self):
        self.assertEqual(main(["record", "pr", "6"], paths=self.p), 0); self.assertEqual(load_lock(self.p).pr, 6)

    def test_uninitialised(self):
        self.p.repo.unlink(); self.assertEqual(main(["record", "pr", "6"], paths=self.p), 2)


if __name__ == "__main__":
    unittest.main()
