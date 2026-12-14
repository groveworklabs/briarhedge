import json
import re
import unittest
from pathlib import Path

from firstsession.desired import (REQUIRED_CHECKS, Label, epic_body, epic_labels, epic_title, issue_body,
                                  issue_labels, labels, ruleset)
from firstsession.manifest import load


class Desired(unittest.TestCase):
    def setUp(self): self.m = load(Path(__file__).parent / "fixtures/manifest.toml")

    def test_labels(self):
        self.assertEqual(labels(self.m), [
            Label("epic", "Parent tracking issue for a release phase", "5319e7"),
            Label("area:devops", "CI, tooling and releases", "1d76db"),
            Label("area:booking", "Catalogue, reservations and returns", "1d76db")])

    def test_epic(self):
        p = self.m.phases[0]
        self.assertEqual(epic_title(p), "[v0.1.0] Foundation")
        self.assertEqual(epic_labels(p), ["epic", "area:devops", "area:booking"])
        self.assertEqual(epic_body(p, "docs/adr/0001-stack.md"),
            "## Goal\nA member can reserve one tool.\n\n"
            "## Exit Criteria\n- [ ] A reservation survives a restart.\n\n"
            "See `docs/ROADMAP.md` and `docs/adr/0001-stack.md` for full details.\n")

    def test_issue(self):
        i = self.m.phases[0].issues[1]
        self.assertEqual(issue_labels(i), ["area:booking"])
        self.assertEqual(issue_body(i),
            "## Scope\nA member reserves an available tool for a date range.\n\n"
            "## Acceptance Criteria\n- [ ] A reservation for an available tool succeeds.\n"
            "- [ ] An overlapping reservation is rejected.\n")

    def test_scaffold_issue_lists_the_ten_gates_in_order(self):
        body = issue_body(self.m.phases[0].issues[0])
        boxes = re.findall(r"(?m)^- \[ \] (.*)$", body)
        self.assertEqual(len(boxes), 10)
        self.assertEqual(boxes[0], "The service builds and starts from a documented entry point.")
        self.assertEqual(boxes[9], "An example environment file exists and no secret is committed.")

    def test_ruleset(self):
        template = json.loads((Path(__file__).resolve().parents[2] / "templates/protect-main.json").read_text())
        r = ruleset(2, template)
        pr = next(x for x in r["rules"] if x["type"] == "pull_request")["parameters"]
        self.assertEqual(pr["required_approving_review_count"], 2)
        self.assertEqual(template["rules"][3]["parameters"]["required_approving_review_count"], 0)   # not mutated
        checks = next(x for x in r["rules"] if x["type"] == "required_status_checks")["parameters"]
        self.assertEqual([c["context"] for c in checks["required_status_checks"]], list(REQUIRED_CHECKS))


if __name__ == "__main__":
    unittest.main()
