"""The stand-in `gh` in fakegh/: the `gh api` command line it accepts, and the commands of specs/pr.md through it."""

import json
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from dev.fake_github import FakeGitHub
from firstsession.apply import OWNER_STEPS, RULESET_UPDATE_STEP

SHIM = Path(__file__).resolve().parents[1] / "fakegh/gh"
TEMPLATES = Path(__file__).resolve().parents[2] / "templates"
TOKENS = ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN")


class ShimCase(unittest.TestCase):
    """A saved fake GitHub with issue #1, and the shim run on it from a scratch directory."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name); self.state = self.dir / "state.json"
        fake = FakeGitHub(); fake.handle("POST", "issues", {"title": "epic"})
        self.state.write_text(json.dumps(fake.dump()))

    def fake(self) -> FakeGitHub:
        return FakeGitHub.load(json.loads(self.state.read_text()))

    def gh(self, *args: str, stdin: str = "") -> subprocess.CompletedProcess:
        """The shim, with the environment a rehearsal's env.txt sets up."""
        env = {name: value for name, value in os.environ.items() if name not in TOKENS}
        env.update(FAKE_GH_STATE=str(self.state), GH_REPO="octo/demo", GH_HOST="fake.invalid",
                   GH_CONFIG_DIR=str(self.dir / "gh-config"))
        return subprocess.run([str(SHIM), *args], cwd=self.dir, input=stdin, text=True, capture_output=True, env=env)

    def call(self, *args: str, stdin: str = "") -> tuple:
        """The (method, path, body) the fake received from `gh <args>`, which must succeed."""
        done = self.gh(*args, stdin=stdin)
        self.assertEqual(done.returncode, 0, done.stderr)
        return self.fake().calls[-1]


class Options(ShimCase):
    def test_the_method_is_get_unless_fields_or_an_input_are_given(self):
        (self.dir / "b.json").write_text('{"title": "b"}')
        self.assertEqual(self.call("api", "repos/octo/demo/issues/1")[:2], ("GET", "issues/1"))
        self.assertEqual(self.call("api", "repos/octo/demo/issues", "-f", "title=a")[:2], ("POST", "issues"))
        self.assertEqual(self.call("api", "repos/octo/demo/issues", "--input", "b.json")[:2], ("POST", "issues"))

    def test_the_method_in_every_form(self):
        for form in (["-X", "PATCH"], ["-XPATCH"], ["--method", "PATCH"], ["--method=PATCH"]):
            with self.subTest(form=form):
                self.assertEqual(self.call("api", *form, "repos/octo/demo/issues/1", "-f", "title=x")[0], "PATCH")

    def test_raw_fields_are_strings_and_fields_are_typed(self):
        (self.dir / "body.md").write_text('Line one\n"two"\n')
        call = self.call("api", "-X", "PATCH", "repos/octo/demo/issues/1", "-f", "a=true", "--raw-field", "b=3",
                         "-F", "c=true", "-F", "d=false", "-F", "e=null", "-F", "f=-4", "--field", "g=1.5",
                         "-F", "body=@body.md", "-F", "h=@-", "-fi=x=y", stdin="from stdin\n")
        self.assertEqual(call[2], {"a": "true", "b": "3", "c": True, "d": False, "e": None, "f": -4, "g": "1.5",
                                   "body": 'Line one\n"two"\n', "h": "from stdin\n", "i": "x=y"})

    def test_nested_fields_make_objects(self):
        call = self.call("api", "-X", "PATCH", "repos/octo/demo/issues/1", "-f", "a[b][c]=x", "-F", "a[b][d]=true",
                         "-f", "a[e]=1", "-f", "title=t")
        self.assertEqual(call[2], {"a": {"b": {"c": "x", "d": True}, "e": "1"}, "title": "t"})

    def test_fields_go_to_the_query_of_a_get_or_beside_an_input(self):
        self.assertEqual(self.call("api", "-X", "GET", "repos/octo/demo/issues", "-f", "state=all", "-F", "per_page=1",
                                   "-F", "draft=true"),
                         ("GET", "issues?draft=true&per_page=1&state=all", None))
        (self.dir / "b.json").write_text('{"title": "b"}')
        self.assertEqual(self.call("api", "repos/octo/demo/issues", "--input", "b.json", "-f", "x=1"),
                         ("POST", "issues?x=1", {"title": "b"}))
        self.assertEqual(self.call("api", "repos/octo/demo/issues", "--input", "-", stdin='{"title": "c"}'),
                         ("POST", "issues", {"title": "c"}))

    def test_the_output_is_the_body_unless_include_is_given(self):
        self.assertEqual(json.loads(self.gh("api", "repos/octo/demo/issues/1").stdout)["title"], "epic")
        for flag in ("-i", "--include"):
            with self.subTest(flag=flag):
                self.assertTrue(self.gh("api", flag, "repos/octo/demo/issues/1").stdout.startswith("HTTP/1.1 200 OK\n"))

    def test_headers_are_accepted_and_ignored(self):
        for form in (["-H", "Accept: application/vnd.github+json"], ["--header", "X-GitHub-Api-Version: 2022-11-28"]):
            with self.subTest(form=form):
                self.assertEqual(self.call("api", *form, "repos/octo/demo/issues/1")[:2], ("GET", "issues/1"))

    def test_the_path_may_start_with_a_slash_or_name_the_repository_by_placeholder(self):
        for path in ("/repos/octo/demo/issues/1", "repos/{owner}/{repo}/issues/1"):
            with self.subTest(path=path):
                self.assertEqual(self.call("api", path)[:2], ("GET", "issues/1"))

    def test_an_error_status_exits_1_and_prints_the_body(self):
        done = self.gh("api", "repos/octo/demo/issues/99")
        self.assertEqual((done.returncode, json.loads(done.stdout)["message"]), (1, "Not Found"))
        self.assertIn("(HTTP 404)", done.stderr)
        done = self.gh("api", "repos/octo/demo/issues", "--input", "-", stdin="not JSON")
        self.assertEqual(done.returncode, 1); self.assertIn("(HTTP 400)", done.stderr)

    def test_what_is_not_supported_exits_2_with_one_line_naming_it(self):
        for argv, named in ((["api", "repos/octo/demo/issues", "--jq", ".[].title"], "--jq"),
                            (["api", "--paginate", "repos/octo/demo/issues"], "--paginate"),
                            (["pr", "create", "--fill"], "gh pr"),
                            ([], "gh"),
                            (["api", "licenses/mit"], "licenses/mit"),
                            (["api", "repos/octo/demo/issues", "-f", "labels[]=epic"], "labels[]"),
                            (["api", "repos/octo/demo/issues", "-f", "a[b=x"], "a[b"),
                            (["api", "repos/octo/demo/issues", "-f", "a=1", "-f", "a[b]=2"], "a[b]"),
                            (["api", "repos/octo/demo/issues", "-f", "title"], "title"),
                            (["api", "repos/octo/demo/issues", "-X"], "-X"),
                            (["api", "repos/octo/demo/issues", "-F", "body=@missing.md"], "missing.md"),
                            (["api"], "api")):
            with self.subTest(argv=argv):
                done = self.gh(*argv)
                self.assertEqual((done.returncode, done.stdout), (2, ""))
                self.assertEqual(len(done.stderr.splitlines()), 1, done.stderr)
                self.assertIn(named, done.stderr)
        self.assertEqual(len(self.fake().calls), 1)                         # none of them reached the fake

    def test_a_state_that_cannot_be_read_exits_2_with_one_line(self):
        for text in ("not JSON", '{"owner": "octo"}'):
            with self.subTest(text=text):
                self.state.write_text(text)
                done = self.gh("api", "repos/octo/demo/issues/1")
                self.assertEqual((done.returncode, done.stdout), (2, ""))
                self.assertEqual(len(done.stderr.splitlines()), 1, done.stderr)
                self.assertIn("fake gh: cannot load", done.stderr)


class PrSpecCommands(ShimCase):
    """The `gh api` commands of specs/pr.md, as an agent or the owner would type them."""

    def test_open_the_docs_pull_request_then_update_its_body(self):
        body = self.dir / "body.md"; body.write_text("## Summary\n\nFirst draft.\n")
        opened = self.gh("api", "-X", "POST", "repos/octo/demo/pulls", "-f", "title=docs: establish the product spec",
                         "-f", "head=docs/first-session", "-f", "base=main", "-F", f"body=@{body}")
        self.assertEqual(opened.returncode, 0, opened.stderr)
        number = json.loads(opened.stdout)["number"]
        body.write_text("## Summary\n\nWith the final report.\n")
        updated = self.gh("api", "-X", "PATCH", f"repos/octo/demo/pulls/{number}", "-F", f"body=@{body}")
        self.assertEqual(updated.returncode, 0, updated.stderr)
        pull = self.fake().pulls[number]
        self.assertEqual((number, pull["title"], pull["state"], pull["head"]["ref"], pull["base"]["ref"], pull["body"]),
                         (2, "docs: establish the product spec", "open", "docs/first-session", "main",
                          "## Summary\n\nWith the final report.\n"))

    def test_create_the_docs_branch_then_move_it_forward(self):
        first, second = "1" * 40, "2" * 40
        created = self.gh("api", "-X", "POST", "repos/octo/demo/git/refs", "-f", "ref=refs/heads/docs/first-session",
                          "-f", f"sha={first}")
        moved = self.gh("api", "-X", "PATCH", "repos/octo/demo/git/refs/heads/docs/first-session",
                        "-f", f"sha={second}")
        self.assertEqual((created.returncode, moved.returncode), (0, 0), created.stderr + moved.stderr)
        self.assertEqual(self.fake().refs, {"refs/heads/docs/first-session": second})


class OwnerSteps(ShimCase):
    """The commands `apply` gives the owner for a refused step, as the owner would type them."""

    def owner_gh(self, command: str) -> subprocess.CompletedProcess:
        argv = shlex.split(command.replace("{o}/{r}", "octo/demo").replace("{id}", "1"))
        self.assertEqual(argv[0], "gh")
        return self.gh(*argv[1:])

    def test_the_stand_in_takes_every_owner_step(self):
        (self.dir / "scaffold/session").mkdir(parents=True)
        shutil.copy(TEMPLATES / "protect-main.json", self.dir / "scaffold/session/protect-main.json")
        for item, (command, _) in [*OWNER_STEPS.items(), ("G-RULESET", RULESET_UPDATE_STEP)]:
            with self.subTest(item=item, command=command):
                done = self.owner_gh(command)
                self.assertNotEqual(done.returncode, 2, done.stderr)

    def test_the_secret_scanning_step_turns_on_both_features(self):
        done = self.owner_gh(OWNER_STEPS["G-SECRET-SCANNING"][0])
        self.assertEqual(done.returncode, 0, done.stderr)
        security = self.fake().repo_settings["security_and_analysis"]
        self.assertEqual((security["secret_scanning"], security["secret_scanning_push_protection"]),
                         ({"status": "enabled"}, {"status": "enabled"}))


if __name__ == "__main__":
    unittest.main()
