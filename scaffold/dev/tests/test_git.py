import os
import sys
import tempfile
import textwrap
import unittest
import unittest.mock
from pathlib import Path

from firstsession.git import PUSH_CHECK_TIMED_OUT, Git, parse_remote


def new_repo(root: Path) -> Git:
    """An empty repository at root with a local identity and no signing."""
    root.mkdir(parents=True, exist_ok=True)
    g = Git(root); g.run("init", "-q")
    for key, value in (("user.name", "Scaffold Tests"), ("user.email", "tests@example.invalid"), ("commit.gpgsign", "false")):
        g.run("config", key, value)
    return g


def fake_ssh(path: Path, label: str, sleep: float = 0) -> Path:
    """An ssh stand-in that prints its label, its session, whether it can open a terminal and the two no-prompt
    variables to stderr, then fails."""
    path.write_text(f"#!{sys.executable}\n" + textwrap.dedent(f"""\
        import os, sys, time
        try:
            open("/dev/tty").close(); tty = "tty"
        except OSError:
            tty = "notty"
        print("{label}", "sid=%d" % os.getsid(0), tty, "prompt=%s" % os.environ.get("GIT_TERMINAL_PROMPT"),
              "askpass=%s" % os.environ.get("SSH_ASKPASS_REQUIRE"), file=sys.stderr)
        time.sleep({sleep})
        sys.exit(255)
        """))
    path.chmod(0o755)
    return path


class Remote(unittest.TestCase):
    def test_parse(self):
        for url in ["https://github.com/octo/demo", "https://github.com/octo/demo.git",
                    "git@github.com:octo/demo.git", "ssh://git@github.com/octo/demo.git"]:
            self.assertEqual(parse_remote(url), ("octo", "demo"), url)
        for url in ["/tmp/somewhere.git", "https://gitlab.com/octo/demo.git", "https://github.com/octo"]:
            self.assertIsNone(parse_remote(url), url)

    def test_origin(self):
        with tempfile.TemporaryDirectory() as d:
            g = new_repo(Path(d))
            self.assertIsNone(g.origin())
            g.run("remote", "add", "origin", "https://github.com/octo/demo.git")
            self.assertEqual(g.origin(), ("octo", "demo"))


@unittest.skipUnless(os.name == "posix", "the push check runs in a new session only on POSIX")
class PushCheck(unittest.TestCase):
    """can_push against an ssh remote whose ssh is a fake: `ssh` on PATH unless the test configures another."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); d = Path(self.tmp.name)
        self.bin = d / "bin"; self.bin.mkdir(); fake_ssh(self.bin / "ssh", "path-ssh")
        self.g = new_repo(d / "repo"); self.g.run("commit", "-q", "--allow-empty", "-m", "first")
        self.g.run("remote", "add", "origin", "ssh://git@example.invalid/octo/demo.git")
        unset = ("GIT_SSH_COMMAND", "GIT_SSH", "GIT_TERMINAL_PROMPT", "SSH_ASKPASS_REQUIRE")
        env = {k: v for k, v in os.environ.items() if k not in unset}
        env["PATH"] = f"{self.bin}{os.pathsep}{os.environ['PATH']}"
        patcher = unittest.mock.patch.dict(os.environ, env, clear=True); patcher.start(); self.addCleanup(patcher.stop)

    def test_can_push_never_prompts(self):
        ok, message = self.g.can_push()
        self.assertFalse(ok); self.assertIn("path-ssh", message)
        self.assertNotIn(f"sid={os.getsid(0)} ", message)                  # a new session: no controlling terminal
        self.assertIn(" notty ", message); self.assertIn("prompt=0", message); self.assertIn("askpass=never", message)

    def test_can_push_uses_the_users_ssh_command(self):
        mine = fake_ssh(Path(self.tmp.name) / "my-ssh", "configured-ssh")
        self.g.run("config", "core.sshCommand", str(mine))
        ok, message = self.g.can_push()
        self.assertFalse(ok); self.assertIn("configured-ssh", message); self.assertNotIn("path-ssh", message)

    def test_a_push_check_that_hangs_times_out(self):
        self.g.run("config", "core.sshCommand", str(fake_ssh(Path(self.tmp.name) / "slow-ssh", "slow-ssh", sleep=3)))
        with unittest.mock.patch("firstsession.git.PUSH_CHECK_TIMEOUT", 0.5):
            self.assertEqual(self.g.can_push(), (False, "the push check timed out after 0.5 seconds"))
        self.assertTrue("the push check timed out after 0.5 seconds".startswith(PUSH_CHECK_TIMED_OUT))


if __name__ == "__main__":
    unittest.main()
