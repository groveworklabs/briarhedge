import unittest

from firstsession.markers import BANNER_BEGIN, BANNER_END, find_markers, fixed_chunks, strip_banner


class Markers(unittest.TestCase):
    def test_find(self):
        text = "a\n<!-- scaffold:write documents.md#x -->\nfeat(scaffold): y\n# scaffold: z\n"
        self.assertEqual([n for n, _ in find_markers(text)], [2, 4])

    def test_banner_is_not_a_marker_and_can_be_stripped(self):
        text = f"{BANNER_BEGIN}\n# First session pending\n{BANNER_END}\n\n# Lendwell agents\n"
        self.assertEqual(find_markers(text), []); self.assertEqual(strip_banner(text), "# Lendwell agents\n")

    def test_fixed_chunks(self):
        self.assertEqual(fixed_chunks("A\n\n<!-- scaffold:write s.md#a -->\n\nB\nC\n<!-- scaffold:write s.md#b -->\n"), ["A", "B\nC"])


if __name__ == "__main__":
    unittest.main()
