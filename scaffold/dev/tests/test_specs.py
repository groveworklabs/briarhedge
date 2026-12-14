import re
import tempfile
import unittest
from pathlib import Path

from firstsession.manifest import SCAFFOLD_GATES, load
from firstsession.sections import REQUIRED

SPECS = Path(__file__).resolve().parents[2] / "specs"
ROOT = Path(__file__).resolve().parents[3]


def anchors(path):                         # GitHub-style slugs of every heading
    return {re.sub(r"[^a-z0-9 -]", "", h.lower()).strip().replace(" ", "-")
            for h in re.findall(r"(?m)^#{1,6} (.+)$", path.read_text())}


def section(name, heading):                # the text under a level-2 heading, up to the next one
    return re.search(rf"(?ms)^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", (SPECS / name).read_text()).group(1)


class Specs(unittest.TestCase):
    def test_all_eight_exist_with_the_common_parts(self):
        for name in ["brief", "research", "product", "adr", "roadmap", "agents", "documents", "pr"]:
            text = (SPECS / f"{name}.md").read_text()
            for part in ["Purpose", "Required content", "The bar", "Example"]:
                self.assertIn(part, text, name)
            self.assertNotRegex(text, r"\b(TODO|TBD)\b", name)

    def test_every_marker_reference_resolves(self):
        refs = set()
        for f in [*(ROOT / "scaffold/templates").rglob("*"), ROOT / ".github/copilot-instructions.md"]:
            if f.is_file(): refs |= set(re.findall(r"scaffold:write (\S+)", f.read_text(errors="ignore")))
        self.assertEqual(len(refs), 8)
        for ref in refs:
            file, anchor = ref.split("#"); self.assertIn(anchor, anchors(SPECS / file), ref)

    def test_checked_documents_list_the_keywords_the_check_uses(self):
        for doc, spec in {"product": "product.md", "adr": "adr.md", "agents": "agents.md", "readme": "documents.md"}.items():
            text = (SPECS / spec).read_text().lower()
            for section, keywords in REQUIRED[doc].items():
                self.assertIn(keywords[0], text, f"{spec}: {section}")

    def test_adr_spec_has_the_seven_challenge_questions(self):
        text = (SPECS / "adr.md").read_text().lower()
        for phrase in ["two runtimes", "both be written", "peers manage without", "one vendor",
                       "target user operate", "contradict each other", "makes hard"]:
            self.assertIn(phrase, text)

    def test_roadmap_spec_names_every_gate_and_manifest_table(self):
        text = (SPECS / "roadmap.md").read_text()
        for gate in SCAFFOLD_GATES: self.assertIn(f"`{gate}`", text)
        for table in ["[project]", "[milestone]", "[[areas]]", "[[phases]]", "[[phases.issues]]",
                      "[phases.issues.gates]", "[release]", "[horizons]"]:
            self.assertIn(table, text)

    def test_roadmap_spec_example_is_a_valid_manifest(self):
        block = re.search(r"```toml\n(.*?)```", (SPECS / "roadmap.md").read_text(), re.S).group(1)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "m.toml"; p.write_text(block); self.assertEqual(load(p).project.name, "Lendwell")

    def test_baas_links_are_pinned(self):
        for f in SPECS.glob("*.md"):
            for url in re.findall(r"https://github\.com/edward-sf/baas\.to/\S+", f.read_text()):
                self.assertIn("/blob/a86c41f0ce93745ac3399d5f0d8ee6de5554fc2e/", url, f.name)

    def test_specs_stay_stack_neutral(self):
        for f in SPECS.glob("*.md"):
            self.assertNotRegex(f.read_text(), r"(?i)\b(stripe|webhook|ledger)\b", f.name)

    def test_baas_is_another_project_read_for_shape_not_content(self):
        for f in SPECS.glob("*.md"):
            self.assertNotIn("unrelated", f.read_text().lower(), f.name)
        for name in ["adr.md", "agents.md", "documents.md", "product.md", "research.md"]:
            see_also = section(name, "See also")
            for phrase in ["another project", "shape and depth", "your own brief and research",
                           "even if its domain is close to yours", "Nothing here depends on opening",
                           "https://github.com/edward-sf/baas.to/"]:
                self.assertIn(phrase, see_also, name)

    def test_research_spec_covers_partial_web_access(self):
        text = section("research.md", "Required content")
        for phrase in ["partial", "could not be opened", "no claim", "uncertain", "the ADR's trade-offs", "no waiver"]:
            self.assertIn(phrase, text)
        consequences = section("adr.md", "Required content").split("### Consequences")[1].split("\n### ")[0]
        for phrase in ["partial", "trade-offs", "could not be opened", "uncertain"]:
            self.assertIn(phrase, consequences)

    def test_research_notes_record_the_users_pains_for_a_thin_brief(self):
        text = section("research.md", "Required content")
        for phrase in ["pains", "issues, release notes or documentation", "link", "`docs/PRODUCT.md`"]:
            self.assertIn(phrase, text)
        self.assertIn("pains the research notes record", section("product.md", "Required content"))

    def test_pr_body_lists_the_assumptions_waiting_on_the_owner(self):
        text = section("pr.md", "Required content")
        for phrase in ["decision waiting on the owner", "labelled assumption", "working title"]:
            self.assertIn(phrase, text)

    def test_brief_spec_keeps_questions_few_and_states_assumptions(self):
        text = section("brief.md", "Required content")
        for phrase in ["changes the product or the stack", "assumption", "at most six", "one at a time",
                       "working title", "decision for the owner", "pull request", "in the documents you write",
                       "generated from the manifest carry the name as given", "`render` and `apply` again"]:
            self.assertIn(phrase, text)
        self.assertNotIn("ask for one", text)

    def test_renaming_the_product_keeps_the_installed_files_passing(self):
        brief = section("brief.md", "Required content")
        for phrase in ["`CONTRIBUTING.md` and `SECURITY.md`", "filled into their fixed text",
                       "`F-CONTRIBUTING` and `F-SECURITY` pass", "After `finish`", "ordinary edit"]:
            self.assertIn(phrase, brief)
        fixed = section("documents.md", "Required content").split("### Fixed text and marked places")[1].split("\n### ")[0]
        for phrase in ["renames the product", "the one change to fixed text that is allowed"]:
            self.assertIn(phrase, fixed)

    def test_brief_spec_records_the_confirmation_verbatim_under_its_heading(self):
        for part in ["Required content", "The bar", "Example"]:
            self.assertIn("`## Confirmation`", section("brief.md", part), part)
        playback = section("brief.md", "Required content").split("### The playback")[1].split("\n### ")[0]
        for phrase in ["verbatim", "`scaffold/session/brief.md`", "wait", "only once you have the owner's words"]:
            self.assertIn(phrase, playback)

    def test_product_spec_draws_pains_from_research_when_the_brief_is_thin(self):
        for part in ["Required content", "The bar"]:
            text = section("product.md", part)
            for phrase in ["research", "source", "confirm at Gate 1"]:
                self.assertIn(phrase, text, part)

    def test_hygiene_files_may_ignore_the_stacks_secrets(self):
        text = section("documents.md", "Hygiene files")
        for phrase in ["secrets", "signing keys", "credential files", "before", "scaffold sub-issue"]:
            self.assertIn(phrase, text)

    def test_hygiene_files_take_the_chosen_language_now_and_other_tools_later(self):
        text = " ".join(section("documents.md", "Hygiene files").split())
        for phrase in ["build output and dependency directories of the chosen language and framework",
                       "are allowed now", "tools not chosen yet, such as CI tools, editors or deploy tools",
                       "wait for the scaffold sub-issue", "no line for an editor or a deploy tool"]:
            self.assertIn(phrase, text)

    def test_branch_examples_take_the_real_numbers_at_stage_6(self):
        text = " ".join(section("documents.md", "Contributing branch examples").split())
        for phrase in ["Stage 6", "real numbers", "`release/5-publish-v1.0.0`", "a release sub-issue"]:
            self.assertIn(phrase, text)
        self.assertNotIn("`release/v0.1.0`", text)

    def test_fixed_text_bar_allows_only_the_rename(self):
        self.assertIn("apart from the rename exception", section("documents.md", "The bar"))

    def test_security_intro_states_what_github_does_not_offer(self):
        text = " ".join(section("documents.md", "Security intro").split())
        for phrase in ["not available", "`Protect main` ruleset", "GitHub Free", "secret scanning", "code scanning",
                       "what covers the gap"]:
            self.assertIn(phrase, text)

    def test_baas_outcome_is_not_hinted(self):
        fixed_or_open = section("brief.md", "Required content").split("### Fixed or open")[1].split("\n### ")[0]
        self.assertIn("research decides whether to keep it", fixed_or_open)
        for word in ["baas.to", "replaced", "Python"]:
            self.assertNotIn(word, fixed_or_open)
        for name in ["research.md", "adr.md"]:
            see_also = section(name, "See also")
            self.assertIn("[baas.to's ADR-0001](https://github.com/edward-sf/baas.to/", see_also)
            self.assertNotRegex(see_also, r"\[[^\]]*0001-[^\]]*\]", name)

    def test_pr_spec_agrees_with_the_playbook(self):
        when = " ".join(section("pr.md", "Required content").split("### When to open it")[1].split("\n### ")[0].split())
        self.assertIn("no `F-` item fails", when); self.assertNotIn("should pass", when)
        opening = " ".join(section("pr.md", "Required content").split("### Opening and recording it")[1]
                           .split("\n### ")[0].split())
        self.assertIn("draft body", opening)
        self.assertLess(opening.index("record pr <number>"), opening.index("-X PATCH"))
        checked = " ".join(section("pr.md", "What the check looks for").split())
        self.assertIn("its base branch is the default branch", checked)


if __name__ == "__main__":
    unittest.main()
