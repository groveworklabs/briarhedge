import contextlib
import dataclasses
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from dev.tests.helpers import FIXTURES, LOCK, REPO, fixture_manifest, make_instance
from firstsession.cli import main
from firstsession.manifest import Area
from firstsession.render import DERIVED, INSTALL_ONCE, TemplateError, fill, render_all, roadmap
from firstsession.state import Lock, save_lock


class Render(unittest.TestCase):
    def test_roadmap_matches_the_golden_file(self):
        self.assertEqual(roadmap(fixture_manifest(), REPO, LOCK), (FIXTURES / "roadmap.golden.md").read_text())

    def test_preview_has_no_issue_references(self):
        text = roadmap(fixture_manifest(), REPO, Lock())
        self.assertNotRegex(text, r"#\d")
        self.assertNotIn("https://github.com/octo/demo", text)
        self.assertIn('M1["v0.1.0\\nFoundation"]', text); self.assertIn("- Reserve a tool\n", text)

    def test_three_phases_chain(self):
        m = fixture_manifest()
        mid = dataclasses.replace(m.phases[1], version="v0.2.0", name="Returns",
                                  issues=(dataclasses.replace(m.phases[1].issues[0], key="returns", title="Return a tool"),))
        text = roadmap(dataclasses.replace(m, phases=(m.phases[0], mid, m.phases[1])), REPO, Lock())
        self.assertIn('    M2 --> M3["v1.0.0\\nRelease"]', text); self.assertIn("**3 vertical phases**", text)

    def test_special_characters_are_kept(self):
        m = fixture_manifest(); title = 'Reserve a `tool` "now" | é'
        issue = dataclasses.replace(m.phases[0].issues[1], title=title)
        m = dataclasses.replace(m, phases=(dataclasses.replace(m.phases[0], issues=(m.phases[0].issues[0], issue)), m.phases[1]))
        self.assertIn(f"— {title}\n", roadmap(m, REPO, LOCK))

    def test_chart_labels_escape_quotes_and_entities(self):
        m = fixture_manifest(); name = 'The "core" loop #amp;'
        m = dataclasses.replace(m, phases=(dataclasses.replace(m.phases[0], name=name), m.phases[1]))
        text = roadmap(m, REPO, LOCK)
        self.assertIn('M1["v0.1.0 (#1)\\nThe #quot;core#quot; loop #35;amp;"]', text)
        self.assertIn(f"## Phase 1 — `v0.1.0`: {name} ([#1]", text)

    def test_bug_report_description_takes_any_project_name(self):
        m = fixture_manifest(); name = "Lendwell: tools #2"
        m = dataclasses.replace(m, project=dataclasses.replace(m.project, name=name))
        text = fill((Path(__file__).resolve().parents[2] / "templates/ISSUE_TEMPLATE/bug_report.yml").read_text(), m, REPO)
        self.assertIn(f"\ndescription: >-\n  Report a bug in {name}\nlabels:", text)

    def test_render_all(self):
        m = fixture_manifest(); m = dataclasses.replace(m, areas=(*m.areas, Area("cafe", "Café ☕ and 🔧 repairs")))
        with tempfile.TemporaryDirectory() as d:
            p = make_instance(Path(d)); written = render_all(m, REPO, LOCK, p)
            self.assertEqual(sorted(written), sorted([*DERIVED, *INSTALL_ONCE]))
            self.assertEqual((p.root / ".github/CODEOWNERS").read_text().splitlines()[-1], "* @octo")
            bug_report = (p.root / ".github/ISSUE_TEMPLATE/bug_report.yml").read_text(encoding="utf-8")
            self.assertIn('        - "booking: Catalogue, reservations and returns"', bug_report)
            self.assertIn('        - "cafe: Café ☕ and 🔧 repairs"', bug_report)
            self.assertIn("https://github.com/octo/demo/security/advisories/new",
                          (p.root / ".github/ISSUE_TEMPLATE/config.yml").read_text())
            self.assertIn("Lendwell", (p.root / "CONTRIBUTING.md").read_text())
            self.assertNotIn("{{", (p.root / "SECURITY.md").read_text())

    def test_install_once_keeps_the_agents_work(self):
        with tempfile.TemporaryDirectory() as d:
            p = make_instance(Path(d)); render_all(fixture_manifest(), REPO, LOCK, p)
            (p.root / "CONTRIBUTING.md").write_text("edited"); (p.root / ".github/CODEOWNERS").write_text("edited")
            written = render_all(fixture_manifest(), REPO, LOCK, p)
            self.assertEqual((p.root / "CONTRIBUTING.md").read_text(), "edited")
            self.assertNotIn("CONTRIBUTING.md", written)
            self.assertNotEqual((p.root / ".github/CODEOWNERS").read_text(), "edited")

    def test_unknown_token_is_an_error(self):
        with self.assertRaisesRegex(TemplateError, "nope"): fill("x {{nope}} y", fixture_manifest(), REPO)


class RenderCommand(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.p = make_instance(Path(self.tmp.name))
        self.out, self.err = io.StringIO(), io.StringIO()
        self.quiet = contextlib.ExitStack()
        self.quiet.enter_context(contextlib.redirect_stdout(self.out))
        self.quiet.enter_context(contextlib.redirect_stderr(self.err))
    def tearDown(self): self.quiet.close(); self.tmp.cleanup()

    def render(self) -> list[str]:
        self.out.seek(0); self.out.truncate()
        self.assertEqual(main(["render"], paths=self.p), 0)
        return self.out.getvalue().splitlines()

    def test_prints_written_paths_then_keeps_the_install_once_files(self):
        shutil.copy(FIXTURES / "manifest.toml", self.p.manifest)
        self.assertEqual(self.render(), [*DERIVED, *INSTALL_ONCE])
        self.assertEqual(self.render(), [*DERIVED, *(f"kept  {dest}" for dest in INSTALL_ONCE)])

    def test_uses_the_current_lock(self):
        shutil.copy(FIXTURES / "manifest.toml", self.p.manifest); save_lock(self.p, LOCK)
        self.render()
        self.assertEqual((self.p.root / "docs/ROADMAP.md").read_text(), (FIXTURES / "roadmap.golden.md").read_text())

    def test_needs_repo_json_and_a_valid_manifest(self):
        self.assertEqual(main(["render"], paths=self.p), 2)
        self.assertIn("manifest", self.err.getvalue())
        self.p.manifest.write_text('[project]\nname = "Lendwell"\n')
        self.assertEqual(main(["render"], paths=self.p), 2)
        self.assertIn("phases", self.err.getvalue())
        shutil.copy(FIXTURES / "manifest.toml", self.p.manifest); self.p.repo.unlink()
        self.assertEqual(main(["render"], paths=self.p), 2)
        self.assertIn("init", self.err.getvalue())
        self.assertFalse((self.p.root / "docs/ROADMAP.md").exists())
        self.assertEqual(self.out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
