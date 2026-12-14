import json
import re
import unittest
from pathlib import Path

from firstsession.deliverables import DELIVERABLES
from firstsession.desired import MERGE_SETTINGS


class Registry(unittest.TestCase):
    def test_ids_are_unique_and_grouped(self):
        ids = [d.id for d in DELIVERABLES]
        self.assertEqual(len(ids), 35); self.assertEqual(len(set(ids)), 35)
        for d in DELIVERABLES:
            self.assertEqual(d.group, {"P": "process", "F": "files", "G": "github"}[d.id[0]])

    def test_deliverables_md_lists_exactly_the_registry(self):
        text = (Path(__file__).resolve().parents[2] / "DELIVERABLES.md").read_text()
        self.assertEqual(re.findall(r"(?m)^\| `([PFG]-[A-Z0-9-]+)` \|", text), [d.id for d in DELIVERABLES])

    def test_rows_name_what_the_check_enforces(self):
        text = (Path(__file__).resolve().parents[2] / "DELIVERABLES.md").read_text()
        row = {id: line for id, line in re.findall(r"(?m)^\| `([PFG]-[A-Z0-9-]+)` \|(.*)$", text)}
        for key, value in MERGE_SETTINGS.items():
            self.assertIn(f"`{key}={json.dumps(value) if isinstance(value, bool) else value}`", row["G-MERGE-SETTINGS"])
        self.assertIn("against the default branch", row["G-PR"])
        self.assertIn("record unavailable", text.split("\n| ID |")[0])


if __name__ == "__main__":
    unittest.main()
