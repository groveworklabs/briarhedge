import tempfile
import unittest
from pathlib import Path

from firstsession.manifest import SCAFFOLD_GATES, ManifestError, load

FIX = Path(__file__).parent / "fixtures/manifest.toml"


def load_with(edit):
    """Load the fixture after a text substitution."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "m.toml"
        p.write_text(edit(FIX.read_text()))
        return load(p)


def problems(edit):
    try:
        load_with(edit)
    except ManifestError as e:
        return e.problems
    return []


class ManifestTests(unittest.TestCase):
    def test_loads_the_fixture(self):
        m = load(FIX)
        self.assertEqual((m.project.name, m.project.required_approvals), ("Lendwell", 0))
        self.assertEqual([p.version for p in m.phases], ["v0.1.0", "v1.0.0"])
        self.assertEqual([i.key for i in m.phases[0].issues], ["scaffold", "reserve"])
        self.assertEqual(tuple(m.phases[0].issues[0].gates), SCAFFOLD_GATES)
        self.assertEqual(m.phases[0].issues[1].acceptance[1], "An overlapping reservation is rejected.")
        self.assertEqual((m.release_checklist, m.horizons), (("No open P0 bugs.",), ("Multi-branch libraries.",)))

    def test_reports_every_problem_at_once(self):
        found = problems(lambda t: t.replace('name = "Lendwell"', 'name = ""').replace('"v1.0.0"', '"v0.9.0"'))
        self.assertTrue(any(p.startswith("project.name") for p in found))
        self.assertTrue(any("v1.0.0" in p for p in found))

    def test_rules(self):
        cases = {
            "devops": lambda t: t.replace('name = "devops"', 'name = "ops"'),
            "unknown area": lambda t: t.replace('areas = ["booking"]', 'areas = ["billing"]'),
            "scaffold": lambda t: t.replace('key = "scaffold"', 'key = "setup"'),
            "generated_code": lambda t: t.replace('generated_code = "Not applicable: nothing is generated."\n', ""),
            "unique": lambda t: t.replace('key = "release"', 'key = "reserve"'),
            "v0.1.0": lambda t: t.replace('version = "v0.1.0"', 'version = "v0.2.0"'),
            "acceptance": lambda t: t.replace('acceptance = ["The v1.0.0 release is published."]\n', ""),
            "unknown key": lambda t: t.replace('tagline =', 'tagline = "x"\nslogan ='),
            "required_approvals": lambda t: t.replace("required_approvals = 0", "required_approvals = 11"),
            "horizons": lambda t: t.replace('items = ["Multi-branch libraries."]', "items = []"),
        }
        for expected, edit in cases.items():
            with self.subTest(expected):
                self.assertTrue(any(expected in p for p in problems(edit)), problems(edit))

    def test_patterns_reject_a_trailing_newline(self):
        cases = {
            "areas[1].name": lambda t: t.replace('name = "booking"', 'name = "booking\\n"'),
            "phases[0].issues[1].key": lambda t: t.replace('key = "reserve"', 'key = "reserve\\n"'),
            "phases[1].version": lambda t: t.replace('version = "v1.0.0"', 'version = "v1.0.0\\n"'),
        }
        for location, edit in cases.items():
            with self.subTest(location):
                found = problems(edit)
                self.assertTrue(any(p.startswith(location) and "must match" in p for p in found), found)

    def test_invalid_toml_is_one_problem(self):
        self.assertEqual(len(problems(lambda t: t + "\n[[")), 1)


if __name__ == "__main__":
    unittest.main()
