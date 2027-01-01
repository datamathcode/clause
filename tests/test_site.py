"""The landing page quotes numbers about this repo; this keeps them true.

A count on the page has gone stale three times (180 -> 229 -> 241 tests) because
nothing compared it to the repository. These are cheap checks that fail at the
moment the page stops describing the code, rather than at the moment a reviewer
notices.
"""

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from clause.reference import reference  # noqa: E402

PAGE = ROOT / "site" / "index.html"


def suite_test_count() -> int:
    """Test methods across tests/, which is what `unittest discover` reports."""
    total = 0
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        total += len(re.findall(r"^\s*def test_", path.read_text(encoding="utf-8"), re.M))
    return total


class TestPageNumbers(unittest.TestCase):
    def setUp(self):
        if not PAGE.is_file():
            self.skipTest("site/index.html is not in this tree")
        self.html = PAGE.read_text(encoding="utf-8")

    def test_quoted_test_count_matches_the_suite(self):
        quoted = {int(n) for n in re.findall(r"(\d+)\s+tests\b", self.html)}
        self.assertTrue(quoted, "the page no longer quotes a test count")
        self.assertEqual(quoted, {suite_test_count()},
                         f"page quotes {sorted(quoted)} tests; the suite has {suite_test_count()}")

    def test_quoted_diagnostic_code_count_matches_the_reference(self):
        quoted = {int(n) for n in re.findall(r"(\d+)\s+diagnostic codes\b", self.html)}
        if not quoted:
            return
        self.assertEqual(quoted, {len(reference()["errors"])},
                         f"page quotes {sorted(quoted)} codes; the reference has "
                         f"{len(reference()['errors'])}")

    def test_quoted_task_count_matches_the_manifest(self):
        quoted = {int(n) for n in re.findall(r"(\d+)\s+tasks\b", self.html)}
        if not quoted:
            return
        tasks = len(json.loads((ROOT / "eval" / "tasks" / "manifest.json")
                               .read_text(encoding="utf-8"))["tasks"])
        self.assertEqual(quoted, {tasks},
                         f"page quotes {sorted(quoted)} tasks; the manifest has {tasks}")


if __name__ == "__main__":
    unittest.main()
