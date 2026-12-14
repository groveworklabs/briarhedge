import tempfile
import unittest
from pathlib import Path

from firstsession.paths import Paths
from firstsession.state import (IssueRef, Lock, NotInitialised, RepoIdentity, load_lock, load_repo,
                                load_unavailable, save_lock, save_repo, save_unavailable)


class State(unittest.TestCase):
    def test_round_trips(self):
        with tempfile.TemporaryDirectory() as d:
            p = Paths(Path(d)); p.session.mkdir(parents=True)
            save_repo(p, RepoIdentity("octo", "demo", False, "main"))
            self.assertEqual(load_repo(p).html_url, "https://github.com/octo/demo")
            save_lock(p, Lock(milestone=1, issues={"v0.1.0": IssueRef(1, 1001)}, pr=6))
            self.assertEqual(load_lock(p), Lock(1, {"v0.1.0": IssueRef(1, 1001)}, 6))
            self.assertEqual(load_lock(Paths(Path(d) / "none")), Lock())
            save_unavailable(p, {"F-CODEQL": "why"}); self.assertEqual(load_unavailable(p), {"F-CODEQL": "why"})

    def test_missing_repo_identity(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(NotInitialised):
            load_repo(Paths(Path(d)))


if __name__ == "__main__":
    unittest.main()
