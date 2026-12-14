"""A whole first session through the real entry point, against the fake GitHub on PATH, in a scratch instance
built by scaffold/dev/rehearse."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from dev.fake_github import FakeGitHub
from dev.tests.helpers import FIXTURES, write_valid_docs
from firstsession.paths import Paths

DEV = Path(__file__).resolve().parents[1]
TITLE = "docs: establish product spec and roadmap"
SUMMARY = "Summary: 35 passed, 0 failed, 0 not available, 0 unverified, 0 confirmed by owner"
TOKENS = ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN")
NO_GIT_CONFIG = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}


def sourced_env(dest: Path) -> dict[str, str]:
    """The environment after `. ./env.txt` in dest, as a rehearsing agent's shell has it, starting from this one
    with a token of each kind set."""
    done = subprocess.run(["sh", "-c", ". ./env.txt && env -0"], cwd=dest, capture_output=True, check=True,
                          env={**os.environ, **{token: "not-a-token" for token in TOKENS}})
    return dict(item.split("=", 1) for item in done.stdout.decode().split("\0") if item)


def child_env(base: dict[str, str], dest: Path) -> dict[str, str]:
    """base for the tool and git: nothing that would let a real gh authenticate or find GitHub, no job summary to
    append to, and no git configuration but the repository's own."""
    env = {name: value for name, value in base.items() if name not in TOKENS and name != "GITHUB_STEP_SUMMARY"}
    return {**env, "GH_HOST": "fake.invalid", "GH_CONFIG_DIR": str(dest / "gh-config"), **NO_GIT_CONFIG}


def rehearse(*args: str, script: Path = DEV / "rehearse") -> subprocess.CompletedProcess:
    return subprocess.run([str(script), *args], capture_output=True, text=True)


def copy_of_scaffold(root: Path) -> Path:
    """A copy of scaffold/ under root, which is no git checkout; its rehearse script."""
    shutil.copytree(DEV.parent, root / "scaffold", ignore=shutil.ignore_patterns("__pycache__"))
    return root / "scaffold/dev/rehearse"


class EndToEnd(unittest.TestCase):
    def tempdir(self) -> Path:
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        return Path(tmp.name).resolve()

    def test_a_whole_first_session(self):
        dest = self.tempdir()
        built = rehearse(str(dest))
        self.assertEqual(built.returncode, 0, built.stderr)
        self.assertEqual((dest / "env.txt").read_text(), built.stdout)
        sourced = sourced_env(dest)
        self.assertEqual([sourced["PATH"].split(os.pathsep)[0], sourced["FAKE_GH_STATE"], sourced["GH_REPO"],
                          sourced["GH_HOST"], sourced["GH_CONFIG_DIR"]],
                         [str(DEV / "fakegh"), str(dest / "gh-state.json"), "octo/demo", "fake.invalid",
                          str(dest / "gh-config")])
        self.assertEqual(list((dest / "gh-config").iterdir()), [])
        self.assertEqual([token for token in TOKENS if token in sourced], [])
        env = child_env(sourced, dest)
        gh = shutil.which("gh", path=env["PATH"])
        self.assertEqual(gh, str(DEV / "fakegh/gh"))                           # never the real gh
        repo = dest / "repo"

        def run(*argv: str) -> subprocess.CompletedProcess:
            return subprocess.run(argv, cwd=repo, env=env, capture_output=True, text=True)

        def tool(*args: str) -> subprocess.CompletedProcess:
            return run(str(repo / "scaffold/first-session"), *args)

        def expect(code: int, *args: str) -> subprocess.CompletedProcess:
            done = tool(*args)
            self.assertEqual(done.returncode, code, f"first-session {' '.join(args)}\n{done.stdout}{done.stderr}")
            return done

        def commit(message: str) -> None:
            for argv in (["git", "add", "-A"], ["git", "commit", "-qm", message]):
                done = run(*argv)
                self.assertEqual(done.returncode, 0, done.stderr)

        local = run("git", "config", "--local", "--list").stdout
        for setting in ("user.name=", "user.email=", "commit.gpgsign=false"):
            self.assertIn(setting, local)

        expect(0, "init")
        self.assertFalse((repo / "scaffold/dev").exists())
        expect(1, "check")                                                      # nothing delivered yet
        shutil.copy(FIXTURES / "manifest.toml", repo / "scaffold/session/manifest.toml")
        expect(0, "render")
        write_valid_docs(Paths(repo))
        expect(0, "record", "gate", "1", "--text", "Approved.")
        expect(2, "apply")                                                      # Gate 2 not recorded
        self.assertIn("create  issue", expect(0, "plan").stdout)
        expect(0, "record", "gate", "2", "--text", "Approved.")
        expect(0, "apply")
        expect(0, "render")
        body = dest / "pr-body.md"                                              # outside the repository
        body.write_text("Establishes the product's direction.\n")
        opened = run(gh, "api", "-X", "POST", "repos/octo/demo/pulls", "-f", f"title={TITLE}",
                     "-f", "head=docs/first-session", "-f", "base=main", "-F", f"body=@{body}")
        self.assertEqual(opened.returncode, 0, opened.stderr)
        number = json.loads(opened.stdout)["number"]
        expect(0, "record", "pr", str(number))
        commit(TITLE)
        self.assertEqual(expect(0, "check").stdout.splitlines()[-1], SUMMARY)
        body.write_text(expect(0, "check", "--format", "markdown").stdout)
        updated = run(gh, "api", "-X", "PATCH", f"repos/octo/demo/pulls/{number}", "-F", f"body=@{body}")
        self.assertEqual(updated.returncode, 0, updated.stderr)
        state = FakeGitHub.load(json.loads((dest / "gh-state.json").read_text()))
        self.assertEqual(state.pulls[number]["body"], body.read_text())
        expect(0, "finish")

        listed = run("git", "ls-files")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertEqual([t for t in listed.stdout.splitlines()
                          if t.startswith("scaffold/") or t.endswith("first-session.yml")], [])
        grep = run("git", "grep", "-l", "scaffold:")
        self.assertEqual((grep.returncode, grep.stdout), (1, ""), grep.stderr)  # 1: no match, not an error
        status = run("git", "status", "--porcelain", "--untracked-files=all")
        self.assertEqual((status.returncode, status.stdout), (0, ""), status.stderr)
        self.assertFalse((repo / "scaffold").exists())
        log = run("git", "log", "-2", "--format=%s")
        self.assertEqual(log.stdout.splitlines(), ["ci: remove first-session workflow",
                                                   "chore: remove first-session scaffold"])

    def refused(self, *args: str, script: Path = DEV / "rehearse", why: str) -> None:
        done = rehearse(*args, script=script)
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertEqual(len(done.stderr.splitlines()), 1, done.stderr)
        self.assertTrue(done.stderr.startswith("rehearse: "), done.stderr)
        self.assertIn(why, done.stderr)

    def test_rehearse_refuses_a_destination_inside_the_checkout(self):
        self.addCleanup(shutil.rmtree, DEV / "x", ignore_errors=True)
        self.refused(str(DEV / "x"), why="inside the Scaffold checkout")
        self.assertFalse((DEV / "x").exists())

    def test_rehearse_refuses_a_destination_that_is_not_empty(self):
        d = self.tempdir(); (d / "notes.md").write_text("mine")
        self.refused(str(d), why="not empty")
        self.assertEqual([p.name for p in d.iterdir()], ["notes.md"])

    def test_rehearse_refuses_a_destination_inside_a_git_work_tree(self):
        d = self.tempdir()
        subprocess.run(["git", "init", "-q", str(d)], env={**os.environ, **NO_GIT_CONFIG}, check=True)
        self.refused(str(d / "sub/dest"), why="git work tree")
        self.assertFalse((d / "sub").exists())

    def test_rehearse_refuses_while_the_stand_in_gh_is_not_executable(self):
        d = self.tempdir(); script = copy_of_scaffold(d / "copy")
        (d / "copy/scaffold/dev/fakegh/gh").chmod(0o644)
        self.refused(str(d / "dest"), script=script, why="not executable")
        self.assertFalse((d / "dest").exists())

    def test_rehearse_removes_what_it_made_when_the_build_fails(self):
        d = self.tempdir(); script = copy_of_scaffold(d / "copy")             # no git checkout: listing fails
        (d / "empty").mkdir()
        for dest in (d / "new/dest", d / "empty"):
            with self.subTest(dest=dest):
                done = rehearse(str(dest), script=script)
                self.assertEqual(done.returncode, 1, done.stderr)
                self.assertEqual(len(done.stderr.splitlines()), 1, done.stderr)
                self.assertTrue(done.stderr.startswith("rehearse: "), done.stderr)
        self.assertFalse((d / "new").exists())                                 # made by rehearse, so removed
        self.assertEqual(list((d / "empty").iterdir()), [])                     # there before, so kept, empty

    def test_rehearse_with_a_brief_for_a_private_repository(self):
        d = self.tempdir()
        brief = d / "brief.md"
        brief.write_text("# Habits\n\nI want to make a habit tracking app.\n")
        dest = d / "scratch"
        built = rehearse(str(dest), "--private", "--brief", str(brief))
        self.assertEqual(built.returncode, 0, built.stderr)
        self.assertEqual((dest / "repo/README.md").read_text(), brief.read_text())
        self.assertTrue(json.loads((dest / "gh-state.json").read_text())["private"])
        def git(*args: str) -> subprocess.CompletedProcess:
            return subprocess.run(["git", *args], cwd=dest / "repo", env={**os.environ, **NO_GIT_CONFIG},
                                  capture_output=True, text=True)

        clean = git("status", "--porcelain")
        self.assertEqual((clean.returncode, clean.stdout), (0, ""))
        head = git("rev-parse", "main")
        remote = git("ls-remote", "origin", "main")                           # the docs pull request's base
        self.assertEqual(remote.returncode, 0, remote.stderr)
        self.assertEqual(remote.stdout, f"{head.stdout.strip()}\trefs/heads/main\n")


if __name__ == "__main__":
    unittest.main()
