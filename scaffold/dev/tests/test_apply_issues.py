import copy
import dataclasses
import unittest

from dev.fake_github import FakeGitHub
from dev.tests.helpers import client, fixture_manifest
from firstsession.apply import ApplyError, reconcile_issues
from firstsession.github import GhError
from firstsession.state import Lock


def run(fake, m=None, lock=None, dry_run=False):
    lock = lock if lock is not None else Lock()
    out = reconcile_issues(client(fake), m or fixture_manifest(), lock, "docs/adr/0001-stack.md",
                           dry_run=dry_run, save=lambda l: None)
    return out, lock

def writes(fake): return [(m, p) for m, p, b in fake.calls if m != "GET"]

class ApplyIssues(unittest.TestCase):
    def test_plan_lists_everything_and_writes_nothing(self):
        fake = FakeGitHub(); out, _ = run(fake, dry_run=True)
        self.assertEqual([(a.kind, a.target) for a in out.actions], [
            ("create", 'label "epic"'), ("create", 'label "area:devops"'), ("create", 'label "area:booking"'),
            ("create", 'milestone "v1.0.0"'),
            ("create", 'issue "[v0.1.0] Foundation"'), ("create", 'issue "Scaffold the repository, dev environment and CI"'),
            ("create", 'issue "Reserve a tool"'), ("create", 'issue "[v1.0.0] Release"'), ("create", 'issue "Publish v1.0.0"'),
            ("link", '"Scaffold the repository, dev environment and CI" under "[v0.1.0] Foundation"'),
            ("link", '"Reserve a tool" under "[v0.1.0] Foundation"'), ("link", '"Publish v1.0.0" under "[v1.0.0] Release"')])
        self.assertEqual(writes(fake), [])

    def test_apply_creates_in_roadmap_order(self):
        fake = FakeGitHub(); out, lock = run(fake)
        self.assertEqual({k: v.number for k, v in lock.issues.items()},
                         {"v0.1.0": 1, "scaffold": 2, "reserve": 3, "v1.0.0": 4, "release": 5})
        self.assertEqual(lock.milestone, 1)
        self.assertEqual([i["number"] for i in fake.handle("GET", "issues/1/sub_issues", None)[1]], [2, 3])
        self.assertEqual(fake.issues[3]["milestone"]["number"], 1)
        self.assertEqual([l["name"] for l in fake.issues[1]["labels"]], ["epic", "area:devops", "area:booking"])

    def test_second_apply_changes_nothing(self):
        fake = FakeGitHub(); _, lock = run(fake); fake.calls.clear()
        out, _ = run(fake, lock=lock)
        self.assertEqual((out.actions, writes(fake)), ([], []))

    def test_hand_edited_issue_is_restored(self):
        fake = FakeGitHub(); _, lock = run(fake); fake.issues[3]["title"] = "changed by hand"; fake.calls.clear()
        out, _ = run(fake, lock=lock)
        self.assertEqual([(a.kind, a.target) for a in out.actions], [("update", 'issue "Reserve a tool"')])
        self.assertEqual(writes(fake), [("PATCH", "issues/3")])

    def test_labels_the_manifest_does_not_know_are_kept(self):
        fake = FakeGitHub(); _, lock = run(fake)
        fake.labels["priority:high"] = {"name": "priority:high", "description": "the owner's own", "color": "d73a4a"}
        fake.issues[3]["labels"] = [{"name": "priority:high"}]                  # area:booking removed by hand
        owners = (copy.deepcopy(fake.labels["priority:high"]), copy.deepcopy(fake.issues[1]["labels"]))
        fake.calls.clear()
        out, _ = run(fake, lock=lock)
        self.assertEqual(writes(fake), [("PATCH", "issues/3")])
        self.assertEqual([b for m, p, b in fake.calls if m == "PATCH"], [{"labels": ["area:booking", "priority:high"]}])
        self.assertEqual((fake.labels["priority:high"], fake.issues[1]["labels"]), owners)
        fake.calls.clear(); run(fake, lock=lock)
        self.assertEqual(writes(fake), [])

    def test_lost_lock_adopts_by_title(self):
        fake = FakeGitHub(); run(fake); fake.calls.clear()
        _, lock = run(fake, lock=Lock())
        self.assertEqual(lock.issues["release"].number, 5)
        self.assertNotIn(("POST", "issues"), writes(fake))

    def test_pull_request_with_the_same_title_is_not_adopted(self):
        fake = FakeGitHub(); fake.handle("POST", "milestones", {"title": "v1.0.0", "description": "x"})
        fake.add_pull(1, "Reserve a tool", "docs/x", milestone=1)
        _, lock = run(fake)
        self.assertNotEqual(lock.issues["reserve"].number, 1)

    def test_failure_midway_keeps_progress_and_resumes(self):
        fake = FakeGitHub(); fake.fail_after[("POST", "issues")] = 2; saved = []
        lock = Lock()
        with self.assertRaises(GhError):
            reconcile_issues(client(fake), fixture_manifest(), lock, "docs/adr/0001-stack.md",
                             dry_run=False, save=lambda l: saved.append(len(l.issues)))
        self.assertEqual(saved[-1], 2)
        fake.fail_after.clear(); run(fake, lock=lock)
        titles = [i["title"] for i in fake.issues.values()]
        self.assertEqual((len(titles), len(set(titles))), (5, 5))

    def test_removed_entry_is_reported_not_closed(self):
        fake = FakeGitHub(); _, lock = run(fake); fake.calls.clear()
        trimmed = dataclasses.replace(fixture_manifest(), phases=(
            dataclasses.replace(fixture_manifest().phases[0], issues=fixture_manifest().phases[0].issues[:1]),
            fixture_manifest().phases[1]))
        out, _ = run(fake, m=trimmed, lock=lock)
        self.assertEqual(out.orphans, ["#3 Reserve a tool"])
        self.assertEqual(fake.issues[3]["state"], "open"); self.assertEqual(writes(fake), [])

    def test_a_sub_issue_moved_to_another_phase_moves_to_its_epic(self):
        fake = FakeGitHub(); _, lock = run(fake); m = fixture_manifest()
        foundation, release = m.phases
        reserve = foundation.issues[1]
        moved = dataclasses.replace(m, phases=(dataclasses.replace(foundation, issues=foundation.issues[:1]),
                                               dataclasses.replace(release, issues=release.issues + (reserve,))))
        fake.calls.clear()
        out, _ = run(fake, m=moved, lock=lock)
        self.assertEqual(fake.sub_issues, {1: [2], 4: [5, 3]})
        self.assertIn(("POST", "issues/4/sub_issues", {"sub_issue_id": 1003, "replace_parent": True}), fake.calls)
        self.assertIn(("link", '"Reserve a tool" under "[v1.0.0] Release"'), [(a.kind, a.target) for a in out.actions])
        fake.calls.clear(); out, _ = run(fake, m=moved, lock=lock)
        self.assertEqual((out.actions, writes(fake)), ([], []))

    def test_refused_issue_creation_stops_and_reports(self):
        fake = FakeGitHub(); fake.refuse.add(("POST", "issues")); out, _ = run(fake)
        self.assertEqual([(r.item, r.command) for r in out.refusals], [("G-EPICS", "scaffold/first-session apply")])
        self.assertEqual(writes(fake).count(("POST", "issues")), 1)

    def test_unexpected_status_raises(self):
        fake = FakeGitHub(); fake.handle = lambda m, p, b: (500, {"message": "boom"})
        with self.assertRaisesRegex(ApplyError, "boom"): run(fake)

    def test_special_characters_survive(self):
        m = fixture_manifest(); title = 'Reserve a `tool` "now" | é'
        issue = dataclasses.replace(m.phases[0].issues[1], title=title)
        m = dataclasses.replace(m, phases=(dataclasses.replace(m.phases[0], issues=(m.phases[0].issues[0], issue)), m.phases[1]))
        fake = FakeGitHub(); run(fake, m=m)
        self.assertEqual(fake.issues[3]["title"], title)
