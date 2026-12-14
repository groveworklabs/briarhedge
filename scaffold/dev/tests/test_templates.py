import json
import re
import unittest
from pathlib import Path


class Templates(unittest.TestCase):
    T = Path(__file__).resolve().parents[2] / "templates"
    def test_contributing_lists_the_enforced_types_and_prefixes(self):
        wf = (Path(__file__).resolve().parents[3] / ".github/workflows/pr-conventions.yml").read_text()
        title_types, branch_types = [m.split("|") for m in re.findall(r'r"\^?\(?\(?((?:[a-z]+\|)+[a-z]+)\)', wf)[:2]]
        text = (self.T / "CONTRIBUTING.md").read_text()
        for t in title_types: self.assertIn(f"`{t}`", text)
        for t in branch_types: self.assertIn(f"`{t}/`", text)

    def test_contributing_states_atomicity_and_branch_ownership(self):
        text = (self.T / "CONTRIBUTING.md").read_text()
        for s in ["Each sub-issue is sized for one or two focused pull requests.",
                  "No branch carries work for two issues.", "Each pull request addresses exactly one sub-issue.",
                  "The pull request that completes it uses `Closes #<number>`; when a sub-issue needs a second "
                  "pull request, the earlier one uses `Refs #<number>`."]:
            self.assertIn(s, text)

    def test_markers(self):
        found = {f.name: re.findall(r"<!-- scaffold:write (\S+) -->", f.read_text())
                 for f in [self.T / "CONTRIBUTING.md", self.T / "SECURITY.md", self.T / "PULL_REQUEST_TEMPLATE.md"]}
        self.assertEqual(found, {
            "CONTRIBUTING.md": ["documents.md#contributing-branch-examples", "documents.md#contributing-title-examples",
                                "documents.md#contributing-invariants", "documents.md#contributing-compatibility"],
            "SECURITY.md": ["documents.md#security-intro", "documents.md#security-invariants"],
            "PULL_REQUEST_TEMPLATE.md": ["documents.md#pr-template-invariants"]})

    def test_security_keeps_private_reporting_and_48_hours(self):
        text = (self.T / "SECURITY.md").read_text()
        self.assertIn("48 hours", text); self.assertIn("Private Vulnerability Reporting", text)

    def test_security_fixes_reach_main_through_pull_requests(self):
        text = (self.T / "SECURITY.md").read_text()
        self.assertNotIn("directly to `main`", text)
        self.assertIn("security fixes for `{{name}}` reach `main` through pull requests like any change and ship in "
                      "the next minor or patch release", text)

    def test_contributing_claims_the_ruleset_only_where_github_offers_it(self):
        text = (self.T / "CONTRIBUTING.md").read_text()
        self.assertNotIn("The `main` branch is protected by an active", text)
        for phrase in ["Where GitHub offers rulesets to this repository", "**Protect main**",
                       "`SECURITY.md` lists any protection GitHub does not offer it"]:
            self.assertIn(phrase, text)

    def test_contributing_links_prs_by_the_closes_and_refs_rule(self):
        bullet = next(line for line in (self.T / "CONTRIBUTING.md").read_text().splitlines() if "**Linking PRs:**" in line)
        for phrase in ["The pull request that completes a sub-issue uses `Closes #<number>`",
                       "the earlier one uses `Refs #<number>`"]:
            self.assertIn(phrase, bullet)

    def test_ruleset_template_checks_match_the_jobs(self):
        r = json.loads((self.T / "protect-main.json").read_text())
        ctx = [c["context"] for x in r["rules"] if x["type"] == "required_status_checks" for c in x["parameters"]["required_status_checks"]]
        self.assertEqual(ctx, ["PR Conventions", "Secret scan"])


if __name__ == "__main__":
    unittest.main()
