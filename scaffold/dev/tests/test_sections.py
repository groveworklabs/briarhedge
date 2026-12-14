import unittest

from firstsession.sections import REQUIRED, missing_sections


class Sections(unittest.TestCase):
    REQ = {"problem": ("problem",), "users": ("who", "users")}

    def test_found(self):
        self.assertEqual(missing_sections("## The Problem\ntext\n## Who it is for\ntext\n", self.REQ), [])

    def test_heading_in_a_code_fence_does_not_count(self):
        self.assertEqual(missing_sections("```\n## Problem\n```\ntext\n## Users\nx\n", self.REQ), ["problem"])

    def test_empty_section_is_missing(self):
        self.assertEqual(missing_sections("## Problem\n\n## Users\nx\n", self.REQ), ["problem"])

    def test_subsection_content_counts(self):
        self.assertEqual(missing_sections("## Problem\n### Detail\ntext\n## Users\nx\n", self.REQ), [])

    def test_keyword_needs_a_word_boundary(self):
        self.assertEqual(missing_sections("## Problem\nx\n## Whole design\nx\n", self.REQ), ["users"])

    def test_baas_headings_are_recognised(self):
        doc = "".join(f"## {h}\nx\n" for h in ["1. Problem Statement", "2. Target Users", "3. Product Model (Open-Core Strategy)",
              "4. Five Non-Negotiable Financial Guarantees", "5. System Architecture & Canonical Data Model", "6. Explicit Non-Goals for `v1.0.0`"])
        self.assertEqual(missing_sections(doc, REQUIRED["product"]), [])

    def test_a_lone_title_counts_for_no_section(self):
        doc = "# Architecture Decision Record 0001: Stack\nIntro.\n" + "".join(
            f"## {h}\nx\n" for h in ["Context", "Alternatives Considered", "Consequences", "Review Notes"])
        self.assertEqual(missing_sections(doc, REQUIRED["adr"]), ["decision"])
        self.assertEqual(missing_sections("# Problem\nx\n# Users\nx\n", self.REQ), [])   # several level-1 sections count

    def test_a_heading_counts_for_one_section(self):
        doc = "".join(f"## {h}\nx\n" for h in ["Problem", "Target Users", "Guarantees", "Architecture and Data Model", "Non-Goals"])
        self.assertEqual(missing_sections(doc, REQUIRED["product"]), ["scope"])
        both = {key: REQUIRED["product"][key] for key in ("architecture", "guarantees")}
        self.assertIn(missing_sections("## Design Principles\nx\n", both), [["architecture"], ["guarantees"]])


if __name__ == "__main__":
    unittest.main()
