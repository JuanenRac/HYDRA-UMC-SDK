import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))

from sync_repo_tools import adopts_unified  # noqa: E402

CANONICAL = """def first():
    problems = []
    problems.append(1)
    return problems


def second():
    return []
"""


class UnifiedCopyTests(unittest.TestCase):
    def test_the_same_text_and_one_with_lines_missing_are_copies(self):
        self.assertTrue(adopts_unified(CANONICAL, CANONICAL))
        self.assertTrue(adopts_unified(CANONICAL.replace("    problems.append(1)\n", ""), CANONICAL))

    def test_a_check_cancelled_with_a_line_that_exists_elsewhere_is_not_a_copy(self):
        broken = CANONICAL.replace("def first():\n", "def first():\n    return []\n")
        self.assertFalse(adopts_unified(broken, CANONICAL))

    def test_a_line_moved_out_of_its_block_is_not_a_copy(self):
        self.assertFalse(adopts_unified(CANONICAL.replace("    return problems", "return problems"), CANONICAL))


if __name__ == "__main__":
    unittest.main()
