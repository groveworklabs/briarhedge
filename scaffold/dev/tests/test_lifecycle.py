import contextlib
import io
import os
import shutil
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from dev.fake_github import NO_CODE_SCANNING, NO_SECRET_SCANNING, RULESETS_NEED_A_PLAN, FakeGitHub
from dev.tests import helpers
from dev.tests.helpers import make_instance
from firstsession.cli import main
from firstsession.git import PUSH_CHECK_TIMED_OUT, Git
from firstsession.lifecycle import _put_back, finish, init
from firstsession.markers import BANNER_BEGIN, BANNER_END
from firstsession.state import RepoIdentity, load_repo, save_repo, save_unavailable

IDENTITY = (("user.name", "Scaffold Tests"), ("user.email", "tests@example.invalid"), ("commit.gpgsign", "false"))


@contextlib.contextmanager
def captured():
    """Captures stdout and stderr, so that the test's output stays clean; yields (stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        yield out, err


class Init(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); root = Path(self.tmp.name) / "repo"; root.mkdir()
        self.p = make_instance(root); shutil.rmtree(self.p.session)
        self.p.dev.mkdir(); (self.p.dev / "README.md").write_text("dev")
        self.bare = Path(self.tmp.name) / "origin.git"; Git(Path(self.tmp.name)).run("init", "-q", "--bare", str(self.bare))
        for key, value in IDENTITY:
            Git(self.bare).run("config", key, value)
        g = Git(root); g.run("add", "-A"); g.run("commit", "-qm", "dev files"); g.run("remote", "add", "origin", str(self.bare))
    def tearDown(self): self.tmp.cleanup()

    def test_success(self):
        with captured() as (out, _):
            self.assertEqual(init(self.p, FakeGitHub().runner, {"GH_REPO": "octo/demo"}), 0)
        self.assertFalse(self.p.dev.exists()); self.assertTrue(self.p.session.is_dir())
        self.assertEqual(load_repo(self.p), RepoIdentity("octo", "demo", False, "main"))
        self.assertIn("octo/demo", out.getvalue()); self.assertIn("public", out.getvalue())
        self.assertIn("Next: read Stage 1 in scaffold/PLAYBOOK.md.", out.getvalue())
        self.assertNotIn("GitHub Free", out.getvalue())
        self.assertEqual(Git(self.bare).run("for-each-ref").stdout, "")                      # the access check pushed nothing
        with captured():
            self.assertEqual(init(self.p, FakeGitHub().runner, {"GH_REPO": "octo/demo"}), 0)     # harmless twice

    def test_a_private_repository_hears_what_github_free_offers_only_to_public_ones(self):
        with captured() as (out, _):
            self.assertEqual(init(self.p, FakeGitHub(private=True).runner, {"GH_REPO": "octo/demo"}), 0)
        text = " ".join(out.getvalue().split())
        self.assertIn("Repository: octo/demo (private)", text)
        for phrase in ("GitHub Free plan", "rulesets, secret scanning and push protection, and code scanning",
                       "only to public repositories", "records it as not available"):
            self.assertIn(phrase, text)

    def test_refuses_the_template_itself(self):
        with captured() as (_, err):
            self.assertEqual(init(self.p, FakeGitHub(is_template=True).runner, {"GH_REPO": "octo/demo"}), 2)
        self.assertTrue(self.p.dev.exists()); self.assertFalse(self.p.repo.exists())
        self.assertIn("this is the Scaffold template itself", err.getvalue())

    def test_reports_every_problem_and_changes_nothing(self):
        Git(self.p.root).run("remote", "set-url", "origin", "/nonexistent/remote.git")
        fake = FakeGitHub(default_branch="trunk", has_issues=False)
        with captured() as (_, err):
            self.assertEqual(init(self.p, fake.runner, {"GH_REPO": "octo/demo"}), 2)
        for expected in ['the default branch is "trunk"', "issues are turned off", "cannot push"]:
            self.assertIn(expected, err.getvalue())
        self.assertTrue(self.p.dev.exists()); self.assertFalse(self.p.repo.exists())

    def test_unreadable_repository(self):
        fake = FakeGitHub(); fake.refuse.add(("GET", ""))
        with captured() as (_, err):
            self.assertEqual(init(self.p, fake.runner, {"GH_REPO": "octo/demo"}), 2)
        self.assertIn("gh cannot read octo/demo", err.getvalue()); self.assertTrue(self.p.dev.exists())

    def test_no_repository_known(self):
        Git(self.p.root).run("remote", "set-url", "origin", "/tmp/x.git")
        with captured() as (_, err):
            self.assertEqual(init(self.p, FakeGitHub().runner, {}), 2)
        self.assertIn("set GH_REPO=owner/name", err.getvalue())

    def test_without_gh_repo_the_origin_names_the_repository(self):
        g = Git(self.p.root); g.run("remote", "set-url", "origin", "https://github.com/acme/widget.git")
        g.run("remote", "set-url", "--push", "origin", str(self.bare))          # pushes go to the local bare, not GitHub
        with captured():
            self.assertEqual(init(self.p, FakeGitHub("acme", "widget").runner, {}), 0)
        self.assertEqual(load_repo(self.p), RepoIdentity("acme", "widget", False, "main"))

    def test_refuses_a_gh_repo_that_is_not_the_origin(self):
        g = Git(self.p.root); g.run("remote", "set-url", "origin", "https://github.com/acme/widget.git")
        g.run("remote", "set-url", "--push", "origin", str(self.bare))
        fake = FakeGitHub()
        with captured() as (_, err):
            self.assertEqual(init(self.p, fake.runner, {"GH_REPO": "octo/demo"}), 2)
        self.assertIn("GH_REPO names octo/demo, but origin is acme/widget on GitHub", err.getvalue())
        self.assertEqual(fake.calls, []); self.assertTrue(self.p.dev.exists()); self.assertFalse(self.p.repo.exists())
        with captured():
            self.assertEqual(init(self.p, FakeGitHub("Acme", "Widget").runner, {"GH_REPO": "Acme/Widget"}), 0)

    def test_a_push_check_that_times_out_says_to_check_the_network(self):
        timed_out = f"{PUSH_CHECK_TIMED_OUT} after 60 seconds"
        with unittest.mock.patch.object(Git, "can_push", return_value=(False, timed_out)), captured() as (_, err):
            self.assertEqual(init(self.p, FakeGitHub().runner, {"GH_REPO": "octo/demo"}), 2)
        self.assertIn(f"{timed_out}; check the network and that `origin` is reachable, then run init again",
                      err.getvalue())
        self.assertNotIn("write access", err.getvalue())

    def test_gh_missing(self):
        def gh_missing(argv, stdin):
            raise FileNotFoundError("gh")
        with captured() as (_, err):
            self.assertEqual(init(self.p, gh_missing, {"GH_REPO": "octo/demo"}), 2)
        self.assertIn("the GitHub CLI (gh) is not installed", err.getvalue()); self.assertTrue(self.p.dev.exists())


class Finish(helpers.AppliedInstance, unittest.TestCase):
    def setUp(self):
        super().setUp()
        with captured():
            main(["record", "gate", "1", "--text", "Approved."], paths=self.p); main(["record", "pr", "6"], paths=self.p)
        g = Git(self.p.root); g.run("add", "-A"); g.run("commit", "-qm", "docs: establish product spec and roadmap")

    def head(self) -> str:
        return Git(self.p.root).run("rev-parse", "HEAD").stdout

    def assert_unchanged(self, head: str):
        """The repository is as finish found it: same HEAD, clean tree, Scaffold still there."""
        self.assertEqual(self.head(), head); self.assertTrue(Git(self.p.root).is_clean())
        self.assertTrue((self.p.scaffold / "first-session").is_file())

    def test_success_removes_scaffold_in_two_commits(self):
        cache = self.p.scaffold / "firstsession/__pycache__/cli.cpython-311.pyc"     # ignored, so the tree is clean
        cache.parent.mkdir(); cache.write_bytes(b"")
        with captured() as (out, _):
            self.assertEqual(finish(self.p, self.fake.runner), 0)
        self.assertFalse(self.p.scaffold.exists())
        g = Git(self.p.root)
        self.assertEqual(g.run("log", "-2", "--format=%s").stdout.split("\n")[:2],
                         ["ci: remove first-session workflow", "chore: remove first-session scaffold"])
        tracked = g.ls_files()
        self.assertFalse([t for t in tracked if t.startswith("scaffold/")])
        self.assertNotIn(".github/workflows/first-session.yml", tracked)
        agents = (self.p.root / "AGENTS.md").read_text()
        self.assertNotIn("scaffold:", agents); self.assertIn("Lendwell", agents)
        self.assertEqual(g.run("grep", "-l", "scaffold:", "--", ".").stdout, "")
        self.assertIn("### First-session readiness", out.getvalue()); self.assertIn("git reset --hard HEAD~1", out.getvalue())

    def test_refuses_a_dirty_tree(self):
        head = self.head(); (self.p.root / "README.md").write_text("changed")
        with captured() as (_, err):
            self.assertEqual(finish(self.p, self.fake.runner), 1)
        self.assertEqual(self.head(), head); self.assertTrue((self.p.scaffold / "first-session").is_file())
        self.assertIn("commit or discard your changes first", err.getvalue())

    def test_refuses_while_an_item_fails(self):
        head = self.head(); self.fake.labels.pop("epic")
        with captured() as (_, err):
            self.assertEqual(finish(self.p, self.fake.runner), 1)
        self.assert_unchanged(head)
        self.assertIn("FAIL  G-LABELS  ", err.getvalue()); self.assertIn("finish refused: nothing was removed", err.getvalue())

    def test_refuses_while_an_item_is_unverified_then_accepts_confirmation(self):
        self.fake.refuse.add(("GET", "vulnerability-alerts"))
        with captured() as (_, err):
            self.assertEqual(finish(self.p, self.fake.runner), 1)
        self.assertTrue(self.p.scaffold.exists()); self.assertIn("UNVERIFIED  G-DEPENDABOT-ALERTS  ", err.getvalue())
        with captured():
            main(["record", "confirm", "G-DEPENDABOT-ALERTS", "--text", "It is on."], paths=self.p)
        Git(self.p.root).run("commit", "-qam", "docs: record owner confirmation")
        with captured():
            self.assertEqual(finish(self.p, self.fake.runner), 0)

    def test_not_available_does_not_block(self):
        self.fake.private = True; self.fake.private_vulnerability_reporting = False
        save_repo(self.p, RepoIdentity("octo", "demo", True, "main"))
        save_unavailable(self.p, {"F-CODEQL": "Code Security must be enabled"})
        g = Git(self.p.root); g.run("rm", "-q", ".github/workflows/codeql.yml"); g.run("add", "-A"); g.run("commit", "-qm", "ci: drop codeql")
        with captured():
            self.assertEqual(finish(self.p, self.fake.runner), 0)

    def test_what_github_declines_on_a_private_repository_does_not_block(self):
        """A credential without admin rights on a private repository on GitHub Free: apply hands the settings to the
        owner, GitHub tells the owner the plan does not offer three features, and the agent records its answers."""
        self.fake.private, self.fake.admin = True, False
        self.fake.rulesets.clear(); self.fake.private_vulnerability_reporting = False
        self.fake.refuse |= {("POST", "rulesets"), ("PATCH", ""), ("PUT", "vulnerability-alerts"),
                             ("PUT", "automated-security-fixes"), ("GET", "code-scanning")}
        save_repo(self.p, RepoIdentity("octo", "demo", True, "main"))
        declined = {"G-RULESET": RULESETS_NEED_A_PLAN, "G-SECRET-SCANNING": NO_SECRET_SCANNING,
                    "G-PUSH-PROTECTION": NO_SECRET_SCANNING, "F-CODEQL": NO_CODE_SCANNING}
        with captured() as (out, _):
            self.assertEqual(main(["apply"], paths=self.p, runner=self.fake.runner), 0)
            for id, text in declined.items():
                self.assertEqual(main(["record", "unavailable", id, "--text", text], paths=self.p), 0)
            for id in ("G-MERGE-SETTINGS", "G-DEPENDABOT-UPDATES"):
                self.assertEqual(main(["record", "confirm", id, "--text", "It is on."], paths=self.p), 0)
            self.assertEqual(main(["apply"], paths=self.p, runner=self.fake.runner), 0)         # the records stay
        self.assertIn("- F-CODEQL: reading code scanning was refused", out.getvalue())
        g = Git(self.p.root); g.run("rm", "-q", ".github/workflows/codeql.yml"); g.run("add", "-A")
        g.run("commit", "-qm", "ci: remove CodeQL, code scanning is not available")
        with captured() as (out, _):
            self.assertEqual(finish(self.p, self.fake.runner), 0)
        for id, text in declined.items():
            self.assertIn(f"| NOT AVAILABLE | `{id}` |", out.getvalue())
            self.assertIn(text, out.getvalue())

    def test_a_banner_that_survives_aborts(self):
        agents = self.p.root / "AGENTS.md"
        agents.write_text("".join(line for line in agents.read_text().splitlines(keepends=True) if line.strip() != BANNER_END))
        Git(self.p.root).run("commit", "-qam", "docs: lose the banner's end"); head = self.head()
        with captured() as (_, err):
            self.assertEqual(finish(self.p, self.fake.runner), 1)
        self.assertIn(f"AGENTS.md:1: {BANNER_BEGIN}", err.getvalue())
        self.assert_unchanged(head); self.assertIn(BANNER_BEGIN, agents.read_text())

    def test_a_commit_git_refuses_puts_everything_back(self):
        g = Git(self.p.root); head = self.head()
        g.run("config", "--unset", "user.name"); g.run("config", "--unset", "user.email"); g.run("config", "user.useConfigOnly", "true")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_")) and k != "EMAIL"}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")       # no identity anywhere, as on a bare runner
        with unittest.mock.patch.dict(os.environ, env, clear=True), captured() as (_, err):
            self.assertEqual(finish(self.p, self.fake.runner), 1)
        self.assertIn("Author identity unknown", err.getvalue()); self.assert_unchanged(head)

    def test_a_failure_after_the_first_commit_puts_everything_back(self):
        g = Git(self.p.root); head = self.head(); hooks = self.p.root / ".git/hooks"
        hook = hooks / "commit-msg"; hook.write_text("#!/bin/sh\nif head -n1 \"$1\" | grep -q '^ci:'; then\n"
                                                     "  echo 'no ci commits here' >&2; exit 1\nfi\n")
        hook.chmod(0o755); g.run("config", "core.hooksPath", str(hooks))
        with captured() as (_, err):
            self.assertEqual(finish(self.p, self.fake.runner), 1)
        self.assertIn("no ci commits here", err.getvalue()); self.assert_unchanged(head)

    def test_an_exception_during_removal_puts_everything_back(self):
        head = self.head(); agents = self.p.root / "AGENTS.md"; before = agents.read_bytes(); seen = []
        def fail(text):
            seen.append(agents.read_bytes()); raise OSError("disk full")
        with unittest.mock.patch("firstsession.lifecycle.strip_banner", side_effect=fail), captured() as (_, err):
            self.assertEqual(finish(self.p, self.fake.runner), 1)
        self.assertEqual(seen, [before])                                   # AGENTS.md is not truncated before the strip
        self.assertIn("OSError: disk full", err.getvalue()); self.assert_unchanged(head)
        with unittest.mock.patch("firstsession.lifecycle.strip_banner", side_effect=KeyboardInterrupt), captured():
            with self.assertRaises(KeyboardInterrupt):
                finish(self.p, self.fake.runner)
        self.assert_unchanged(head)

    def test_agents_md_is_kept_byte_for_byte(self):
        agents = self.p.root / "AGENTS.md"
        body = agents.read_bytes()[agents.read_bytes().index(b"# Lendwell"):]
        agents.write_bytes(agents.read_bytes() + b"Caf\xe9 is not UTF-8.\r\n")             # one Latin-1 byte, one CRLF
        Git(self.p.root).run("commit", "-qam", "docs: a stray byte")
        with captured():
            self.assertEqual(finish(self.p, self.fake.runner), 0)
        self.assertEqual(agents.read_bytes(), body + b"Caf\xe9 is not UTF-8.\r\n")

    def test_put_back_resets_before_it_prints(self):
        class Broken(io.StringIO):
            def write(self, s): raise OSError("stderr is gone")
        head = self.head(); Git(self.p.root).run("rm", "-r", "-q", "scaffold")              # half-way through a finish
        with contextlib.redirect_stderr(Broken()), self.assertRaises(OSError):
            _put_back(Git(self.p.root), head.strip(), "boom")
        self.assert_unchanged(head)

    def test_put_back_says_so_when_git_cannot_reset(self):
        with captured() as (_, err):
            self.assertEqual(_put_back(Git(self.p.root), "f" * 40, "boom"), 1)
        self.assertIn(f"could not restore the repository; run: git reset --hard {'f' * 40}", err.getvalue())
        self.assertNotIn("nothing was removed", err.getvalue())


if __name__ == "__main__":
    unittest.main()
