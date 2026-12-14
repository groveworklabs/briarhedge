import dataclasses
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from dev.tests.helpers import FIXTURES, LOCK, REPO, fixture_manifest, make_instance, write_valid_docs
from firstsession.check_files import Status, check_files
from firstsession.deliverables import DELIVERABLES
from firstsession.git import Git
from firstsession.paths import Paths
from firstsession.render import fill, render_all
from firstsession.state import Lock


class CheckFiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.p = make_instance(Path(tmp.name))
        self.m = fixture_manifest(); self.lock = LOCK; self.unavailable = {}
        shutil.copy(FIXTURES / "manifest.toml", self.p.manifest)
        render_all(self.m, REPO, self.lock, self.p); write_valid_docs(self.p)
        Git(self.p.root).run("add", "-A")

    def status(self, id): return {r.id: r for r in self.results()}[id].status

    def results(self):
        return check_files(self.p, self.m, REPO, self.lock, self.unavailable, Git(self.p.root).ls_files())

    def test_a_valid_instance_passes_every_file_item(self):
        self.assertEqual([r for r in self.results() if r.status is not Status.PASS], [])
        self.assertEqual([r.id for r in self.results()], [d.id for d in DELIVERABLES if d.group == "files"])

    def test_missing_section_names_it(self):
        path = self.p.root / "docs/PRODUCT.md"; path.write_text(re.sub(r"(?ms)^## Non-Goals.*?(?=^## |\Z)", "", path.read_text()))
        r = {x.id: x for x in self.results()}["F-PRODUCT"]
        self.assertEqual(r.status, Status.FAIL); self.assertIn("non-goals", r.detail)

    def test_marker_fails_the_file_and_is_located(self):
        (self.p.root / "SECURITY.md").write_text("x\n<!-- scaffold:write documents.md#security-intro -->\n")
        self.assertEqual(self.status("F-SECURITY"), Status.FAIL)
        self.assertIn("SECURITY.md:2", {x.id: x for x in self.results()}["F-MARKERS"].detail)

    def test_write_section_left_empty_fails(self):
        path = self.p.root / "SECURITY.md"; valid = path.read_text(); template = (self.p.templates / "SECURITY.md").read_text()
        path.write_text(fill(re.sub(r"(?m)^<!-- scaffold:write .*\n", "", template), self.m, REPO))
        r = {x.id: x for x in self.results()}["F-SECURITY"]
        self.assertEqual(r.status, Status.FAIL)
        self.assertIn("SECURITY.md", r.detail); self.assertIn("## Core Security Invariants in Scope", r.detail)
        head, _, tail = valid.rpartition("Written for the test.")
        path.write_text(head + "### Invariants" + tail)                          # a heading alone is not written text
        r = {x.id: x for x in self.results()}["F-SECURITY"]
        self.assertEqual(r.status, Status.FAIL); self.assertIn("## Core Security Invariants in Scope", r.detail)
        self.assertNotIn('"# Security Policy"', r.detail)

    def test_edited_fixed_text_fails(self):
        path = self.p.root / "CONTRIBUTING.md"; path.write_text(path.read_text().replace("`feat`", "`feature`"))
        self.assertEqual(self.status("F-CONTRIBUTING"), Status.FAIL)

    def test_renaming_the_product_passes_once_the_filled_in_name_is_replaced(self):
        old, new, items = self.m.project.name, "Toolwell", ("F-CONTRIBUTING", "F-SECURITY")
        self.m = dataclasses.replace(self.m, project=dataclasses.replace(self.m.project, name=new))
        self.assertEqual(render_all(self.m, REPO, self.lock, self.p).count("CONTRIBUTING.md"), 0)   # installed once
        self.assertEqual([self.status(i) for i in items], [Status.FAIL, Status.FAIL])
        for rel in ("CONTRIBUTING.md", "SECURITY.md"):
            path = self.p.root / rel; path.write_text(path.read_text().replace(old, new))
        self.assertEqual([self.status(i) for i in items], [Status.PASS, Status.PASS])

    def test_each_remaining_item_fails_on_what_it_checks(self):
        def write(rel, text): (self.p.root / rel).write_text(text)
        def append(rel, text): write(rel, (self.p.root / rel).read_text() + text)
        def remove(rel): (self.p.root / rel).unlink()
        def edit_fixed(rel): write(rel, (self.p.root / rel).read_text().replace("## Type of Change", "## Kind of Change"))
        cases = [
            ("F-CLAUDE", "CLAUDE.md", lambda: write("CLAUDE.md", "Read AGENTS.md first.\n"),
             "no line that is exactly @AGENTS.md"),
            ("F-CLAUDE", "CLAUDE.md", lambda: remove("CLAUDE.md"), "CLAUDE.md is missing"),
            ("F-COPILOT", ".github/copilot-instructions.md",
             lambda: write(".github/copilot-instructions.md", "Follow the guide.\n\nBe careful.\n\nTest everything.\n"),
             "does not mention AGENTS.md"),
            ("F-COPILOT", ".github/copilot-instructions.md",
             lambda: write(".github/copilot-instructions.md", "See AGENTS.md.\n"), "fewer than three non-blank lines"),
            ("F-CODEOWNERS", ".github/CODEOWNERS", lambda: append(".github/CODEOWNERS", "/docs/ @someone\n"),
             "is not what the tool renders"),
            ("F-ISSUE-TEMPLATES", ".github/ISSUE_TEMPLATE/config.yml",
             lambda: append(".github/ISSUE_TEMPLATE/config.yml", "# edited\n"), "config.yml is not what the tool renders"),
            ("F-ISSUE-TEMPLATES", ".github/ISSUE_TEMPLATE/feature_request.yml",
             lambda: append(".github/ISSUE_TEMPLATE/feature_request.yml", "# edited\n"),
             "feature_request.yml differs from the shipped file"),
            ("F-PR-TEMPLATE", ".github/PULL_REQUEST_TEMPLATE.md", lambda: edit_fixed(".github/PULL_REQUEST_TEMPLATE.md"),
             "the template's fixed text was changed or moved"),
            ("F-SECRET-SCAN", ".github/workflows/secret-scan.yml",
             lambda: append(".github/workflows/secret-scan.yml", "# edit\n"), "differs from the shipped file"),
            ("F-DEPENDABOT", ".github/dependabot.yml", lambda: append(".github/dependabot.yml", "# edit\n"),
             "differs from the shipped file"),
            ("F-HYGIENE", ".gitattributes", lambda: remove(".gitattributes"), "missing: .gitattributes"),
        ]
        for id, rel, change, detail in cases:
            with self.subTest(id=id, detail=detail):
                path = self.p.root / rel; before = path.read_bytes()
                self.assertEqual(self.status(id), Status.PASS)
                change()
                r = {x.id: x for x in self.results()}[id]
                self.assertEqual(r.status, Status.FAIL); self.assertIn(detail, r.detail)
                path.write_bytes(before)

    def test_modified_shipped_workflow_fails(self):
        with (self.p.root / ".github/workflows/pr-conventions.yml").open("a") as f: f.write("# edit\n")
        self.assertEqual(self.status("F-PR-CONVENTIONS"), Status.FAIL)

    def test_paths(self):
        for bad in ["src/main.py", ".github/workflows/ci.yml", "Makefile", "package.json"]:
            with self.subTest(bad):
                r = [x for x in check_files(self.p, self.m, REPO, self.lock, {}, Git(self.p.root).ls_files() + [bad]) if x.id == "F-PATHS"][0]
                self.assertEqual(r.status, Status.FAIL); self.assertIn(bad, r.detail)
        ok = check_files(self.p, self.m, REPO, self.lock, {}, Git(self.p.root).ls_files() + ["docs/img/arch.png", "LICENSE.txt"])
        self.assertEqual([x for x in ok if x.id == "F-PATHS"][0].status, Status.PASS)

    def test_template_tree_itself_is_within_the_allowed_paths(self):
        root = Path(__file__).resolve().parents[3]
        r = [x for x in check_files(Paths(root), None, REPO, Lock(), {}, Git(root).ls_files()) if x.id == "F-PATHS"][0]
        self.assertEqual(r.status, Status.PASS)

    def test_license_may_be_absent_for_a_proprietary_project(self):
        (self.p.root / "LICENSE").unlink(); self.assertEqual(self.status("F-LICENSE"), Status.FAIL)
        self.m = dataclasses.replace(self.m, project=dataclasses.replace(self.m.project, license="proprietary"))
        self.assertEqual(self.status("F-LICENSE"), Status.PASS)

    def test_adr_rules(self):
        adr = self.p.root / "docs/adr/0001-stack.md"; original = adr.read_text()
        adr.write_text(original.replace("Status", "State")); self.assertEqual(self.status("F-ADR"), Status.FAIL)
        adr.write_text(re.sub(r"(?m)^\|.*https?://.*\|\n", "", original, count=1)); self.assertEqual(self.status("F-ADR"), Status.FAIL)
        adr.write_text(original); (self.p.root / "docs/adr/0001-other.md").write_text(original)
        self.assertEqual(self.status("F-ADR"), Status.FAIL)

    def test_roadmap_must_match_and_issues_must_exist(self):
        (self.p.root / "docs/ROADMAP.md").write_text("stale"); self.assertEqual(self.status("F-ROADMAP"), Status.FAIL)
        self.lock = Lock(); render_all(self.m, REPO, self.lock, self.p); self.assertEqual(self.status("F-ROADMAP"), Status.FAIL)

    def test_codeql_when_code_scanning_is_unavailable(self):
        self.unavailable = {"F-CODEQL": "Code Security must be enabled"}
        self.assertEqual(self.status("F-CODEQL"), Status.FAIL)
        (self.p.root / ".github/workflows/codeql.yml").unlink()
        r = {x.id: x for x in self.results()}["F-CODEQL"]
        self.assertEqual((r.status, r.detail), (Status.NOT_AVAILABLE, "Code Security must be enabled"))

    def test_no_manifest_yet(self):
        self.m = None; self.assertEqual(self.status("F-ROADMAP"), Status.FAIL)

    def test_banner_alone_is_not_an_agent_guide(self):
        (self.p.root / "AGENTS.md").write_text((Path(__file__).resolve().parents[3] / "AGENTS.md").read_text())
        self.assertEqual(self.status("F-AGENTS"), Status.FAIL)


if __name__ == "__main__":
    unittest.main()
