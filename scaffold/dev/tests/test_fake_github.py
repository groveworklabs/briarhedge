import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from dev.fake_github import RULESETS_NEED_A_PLAN, FakeGitHub
from firstsession.github import GhError


class Fake(unittest.TestCase):
    def test_issues_get_sequential_numbers_and_ids(self):
        f = FakeGitHub()
        self.assertEqual(f.handle("POST", "issues", {"title": "a"})[1]["number"], 1)
        s, d = f.handle("POST", "issues", {"title": "b"})
        self.assertEqual((s, d["number"], d["id"]), (201, 2, 1002))

    def test_sub_issue_links_by_id(self):
        f = FakeGitHub(); f.handle("POST", "issues", {"title": "epic"}); f.handle("POST", "issues", {"title": "sub"})
        self.assertEqual(f.handle("POST", "issues/1/sub_issues", {"sub_issue_id": 1002})[0], 201)
        self.assertEqual([i["number"] for i in f.handle("GET", "issues/1/sub_issues", None)[1]], [2])

    def test_a_sub_issue_moves_to_another_parent_only_with_replace_parent(self):
        f = FakeGitHub()
        for title in ("epic a", "epic b", "sub"):
            f.handle("POST", "issues", {"title": title})
        self.assertEqual(f.handle("POST", "issues/1/sub_issues", {"sub_issue_id": 1003})[0], 201)
        self.assertEqual(f.handle("POST", "issues/1/sub_issues", {"sub_issue_id": 1003, "replace_parent": True})[0], 422)
        for body in ({"sub_issue_id": 1003}, {"sub_issue_id": 1003, "replace_parent": False}):
            self.assertEqual(f.handle("POST", "issues/2/sub_issues", body)[0], 422)
        self.assertEqual(f.sub_issues, {1: [3]})
        self.assertEqual(f.handle("POST", "issues/2/sub_issues", {"sub_issue_id": 1003, "replace_parent": True})[0], 201)
        self.assertEqual(f.sub_issues, {1: [], 2: [3]})

    def test_pull_requests_appear_in_the_issue_listing(self):
        f = FakeGitHub(); f.handle("POST", "milestones", {"title": "v1.0.0", "description": "d"})
        f.add_pull(9, "Reserve a tool", "docs/x", milestone=1)
        self.assertIn("pull_request", f.handle("GET", "issues?milestone=1&state=all&per_page=100&page=1", None)[1][0])

    def test_non_admin_cannot_see_settings(self):
        d = FakeGitHub(admin=False).handle("GET", "", None)[1]
        self.assertIsNone(d["allow_squash_merge"]); self.assertIsNone(d["security_and_analysis"])

    def test_private_repo_without_paid_security(self):
        f = FakeGitHub(private=True)
        s, d = f.handle("PATCH", "", {"security_and_analysis": {"secret_scanning": {"status": "enabled"}}})
        self.assertEqual((s, d["message"]), (422, "Secret scanning is not available for this repository."))
        self.assertEqual(f.handle("GET", "code-scanning/alerts?per_page=1", None)[0], 403)

    def test_private_repo_on_the_free_plan_declines_rulesets(self):
        f = FakeGitHub(private=True)
        s, d = f.handle("POST", "rulesets", {"name": "Protect main"})
        self.assertEqual((s, d["message"], f.rulesets), (403, RULESETS_NEED_A_PLAN, {}))
        f.rulesets[1] = {"id": 1, "name": "Protect main", "enforcement": "disabled"}
        self.assertEqual(f.handle("PUT", "rulesets/1", {"enforcement": "active"})[0], 403)
        self.assertEqual(f.rulesets[1]["enforcement"], "disabled")
        self.assertEqual(f.handle("GET", "rulesets", None), (200, [{"id": 1, "name": "Protect main"}]))
        for fake in (FakeGitHub(), FakeGitHub(private=True, paid_plan=True)):
            self.assertEqual(fake.handle("POST", "rulesets", {"name": "Protect main"})[0], 201)
        self.assertTrue(FakeGitHub.load(FakeGitHub(paid_plan=True).dump()).paid_plan)

    def test_patching_private_changes_what_a_read_reports(self):
        f = FakeGitHub()
        self.assertEqual(f.handle("PATCH", "", {"private": True})[0], 200)
        self.assertTrue(f.private)
        self.assertTrue(f.handle("GET", "", None)[1]["private"])
        self.assertNotIn("private", f.repo_settings)

    def test_fail_after_counts_successes_from_when_it_is_set(self):
        f = FakeGitHub(); f.handle("POST", "issues", {"title": "seed"})
        f.fail_after[("POST", "issues")] = 2
        f.handle("POST", "issues", {"title": "a"})
        f.calls.clear()
        f.handle("POST", "issues", {"title": "b"})
        with self.assertRaises(GhError):
            f.handle("POST", "issues", {"title": "c"})
        with self.assertRaises(GhError):
            f.handle("POST", "issues", {"title": "d"})
        self.assertEqual(sorted(f.issues), [1, 2, 3])
        f.fail_after.clear()
        self.assertEqual(f.handle("POST", "issues", {"title": "e"})[0], 201)

    def test_fail_after_ignores_requests_that_did_not_succeed(self):
        f = FakeGitHub(); f.fail_after[("POST", "issues")] = 1
        self.assertEqual(f.handle("POST", "issues", {})[0], 422)
        f.refuse.add(("POST", "issues"))
        self.assertEqual(f.handle("POST", "issues", {"title": "a"})[0], 403)
        f.refuse.clear()
        self.assertEqual(f.handle("POST", "issues", {"title": "a"})[0], 201)
        with self.assertRaises(GhError):
            f.handle("POST", "issues", {"title": "b"})

    def test_every_assignment_to_fail_after_starts_a_fresh_count(self):
        key = ("POST", "issues")
        f = FakeGitHub(); f.fail_after[key] = 1
        self.assertEqual(f.handle("POST", "issues", {"title": "a"})[0], 201)
        f.fail_after.clear(); f.fail_after[key] = 1
        self.assertEqual(f.handle("POST", "issues", {"title": "b"})[0], 201)
        f.fail_after[key] = 1
        self.assertEqual(f.handle("POST", "issues", {"title": "c"})[0], 201)
        with self.assertRaises(GhError):
            f.handle("POST", "issues", {"title": "d"})
        del f.fail_after[key]
        self.assertEqual(f.handle("POST", "issues", {"title": "e"})[0], 201)

    def test_a_request_that_raised_is_not_counted(self):
        f = FakeGitHub(); f.fail_after[("POST", "issues")] = 1; f.fail_after[("POST", "")] = 0
        with self.assertRaises(GhError):
            f.handle("POST", "issues", {"title": "a"})
        f.fail_after.pop(("POST", ""))
        self.assertEqual(f.handle("POST", "issues", {"title": "b"})[0], 201)
        with self.assertRaises(GhError):
            f.handle("POST", "issues", {"title": "c"})

    def test_a_not_found_is_not_counted(self):
        f = FakeGitHub(); f.handle("POST", "issues", {"title": "a"})
        f.fail_after[("PATCH", "issues")] = 1
        self.assertEqual(f.handle("PATCH", "issues/99", {"title": "x"})[0], 404)
        self.assertEqual(f.handle("PATCH", "issues/1", {"title": "b"})[0], 200)
        with self.assertRaises(GhError):
            f.handle("PATCH", "issues/1", {"title": "c"})

    def test_opening_a_pull_request(self):
        f = FakeGitHub(); f.handle("POST", "issues", {"title": "epic"})
        opened = {"title": "docs: a", "head": "docs/first-session", "base": "main"}
        s, d = f.handle("POST", "pulls", {**opened, "body": "Hi"})
        self.assertEqual((s, d["number"], d["state"], d["head"]["ref"], d["base"]["ref"], d["body"]),
                         (201, 2, "open", "docs/first-session", "main", "Hi"))
        self.assertRegex(d["head"]["sha"], r"^[0-9a-f]{40}$")
        self.assertEqual(f.pulls[2]["body"], "Hi")
        self.assertIsNone(f.handle("POST", "pulls", {"title": "b", "head": "docs/b", "base": "main"})[1]["body"])
        self.assertEqual(f.handle("GET", "issues/2", None)[1]["body"], "Hi")
        self.assertEqual(f.handle("POST", "pulls", {"title": "c", "base": "main"})[0], 422)        # no head
        self.assertEqual(f.handle("POST", "pulls", opened)[0], 422)                                # already open

    def test_updating_and_listing_pull_requests(self):
        f = FakeGitHub(); f.handle("POST", "pulls", {"title": "a", "head": "docs/a", "base": "main"})
        s, d = f.handle("PATCH", "pulls/1", {"title": "docs: b", "body": "report"})
        self.assertEqual((s, d["title"], d["body"], f.pulls[1]["body"]), (200, "docs: b", "report", "report"))
        self.assertEqual(f.handle("PATCH", "pulls/9", {"body": "x"})[0], 404)
        self.assertEqual(f.handle("PATCH", "pulls/1", {"state": "closed"})[1]["state"], "closed")
        self.assertEqual(f.handle("POST", "pulls", {"title": "c", "head": "docs/a", "base": "main"})[0], 201)
        f.handle("POST", "pulls", {"title": "d", "head": "docs/d", "base": "main"})

        def listed(query: str) -> list[int]:
            return [p["number"] for p in f.handle("GET", f"pulls?{query}", None)[1]]
        self.assertEqual(listed(""), [2, 3])
        self.assertEqual(listed("state=closed"), [1])
        self.assertEqual(listed("state=all&head=octo:docs/a"), [1, 2])
        self.assertEqual(listed("head=octo:docs/a"), [2])
        self.assertEqual(listed("head=other:docs/a"), [])

    def test_branches_are_created_then_moved(self):
        f = FakeGitHub(); ref, first, second = "refs/heads/docs/first-session", "1" * 40, "2" * 40
        s, d = f.handle("POST", "git/refs", {"ref": ref, "sha": first})
        self.assertEqual((s, d["ref"], d["object"]["sha"]), (201, ref, first))
        self.assertEqual(f.handle("POST", "git/refs", {"ref": ref, "sha": second})[0], 422)               # exists
        self.assertEqual(f.handle("POST", "git/refs", {"ref": "refs/heads/x", "sha": "abc"})[0], 422)     # not a sha
        s, d = f.handle("PATCH", "git/refs/heads/docs/first-session", {"sha": second})
        self.assertEqual((s, d["object"]["sha"], f.refs), (200, second, {ref: second}))
        self.assertEqual(f.handle("PATCH", "git/refs/heads/missing", {"sha": second})[0], 422)

    def test_dump_and_load_round_trip(self):
        f = FakeGitHub(); f.handle("POST", "issues", {"title": "a"})
        f.handle("POST", "pulls", {"title": "b", "head": "docs/b", "base": "main", "body": "x"})
        f.handle("POST", "git/refs", {"ref": "refs/heads/docs/b", "sha": "1" * 40})
        loaded = FakeGitHub.load(f.dump())
        self.assertEqual((loaded.issues[1]["title"], loaded.pulls[2]["body"], loaded.refs), ("a", "x", f.refs))

    def test_shim_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            state = Path(d) / "s.json"; state.write_text(json.dumps(FakeGitHub().dump()))
            shim = Path(__file__).resolve().parents[1] / "fakegh/gh"
            out = subprocess.run([str(shim), "api", "--include", "--method", "POST", "repos/octo/demo/issues", "--input", "-"],
                                 input='{"title":"a"}', text=True, capture_output=True, env={**os.environ, "FAKE_GH_STATE": str(state)})
            self.assertTrue(out.stdout.startswith("HTTP/1.1 201"))
            self.assertEqual(FakeGitHub.load(json.loads(state.read_text())).issues[1]["title"], "a")

    def test_shim_carries_the_fail_after_count_between_calls(self):
        with tempfile.TemporaryDirectory() as d:
            f = FakeGitHub(); f.handle("POST", "issues", {"title": "seed"})
            f.fail_after[("POST", "issues")] = 1
            state = Path(d) / "s.json"; state.write_text(json.dumps(f.dump()))
            shim = Path(__file__).resolve().parents[1] / "fakegh/gh"
            argv = [str(shim), "api", "--include", "--method", "POST", "repos/octo/demo/issues", "--input", "-"]
            env = {**os.environ, "FAKE_GH_STATE": str(state)}
            first = subprocess.run(argv, input='{"title":"a"}', text=True, capture_output=True, env=env)
            second = subprocess.run(argv, input='{"title":"b"}', text=True, capture_output=True, env=env)
            self.assertTrue(first.stdout.startswith("HTTP/1.1 201"))
            self.assertEqual((second.returncode, second.stdout), (1, ""))
            self.assertEqual(sorted(FakeGitHub.load(json.loads(state.read_text())).issues), [1, 2])


if __name__ == "__main__":
    unittest.main()
