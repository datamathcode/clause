"""The defect benchmark must stay honest: same rules, no skipped defects."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "eval"))

import defects  # noqa: E402


class TestDefectBenchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = defects.run()

    def test_reference_solutions_pass_every_fixture(self):
        for f in defects.FIXTURES:
            self.assertEqual(defects.clause_verdict(defects.CLAUSE_REF, f["request"]),
                             f["expect"], f["id"])
            self.assertEqual(defects.python_verdict(defects.PY_REF, f["request"]),
                             f["expect"], f["id"])

    def test_compile_defects_are_rejected_before_any_fixture(self):
        for row in self.summary["rows"]:
            if row["expect"] == "compile":
                self.assertTrue(row["clause"]["compile"], row["id"])

    def test_python_has_no_compile_step(self):
        for row in self.summary["rows"]:
            self.assertFalse(row["python"]["compile"], row["id"])

    def test_every_defect_is_caught_somewhere_except_the_known_one(self):
        silent = [r["id"] for r in self.summary["rows"] if not r["caught_by"]]
        self.assertEqual(silent, ["C04"],
                         "a defect caught by nothing is a silently wrong contract; "
                         "C04 (dropped refinement) is the one we know about")

    def test_behavioural_defects_need_the_fixtures_in_both_arms(self):
        for row in self.summary["rows"]:
            if row["expect"] == "fixtures":
                self.assertTrue(row["clause"]["fixture"], row["id"])
                self.assertTrue(row["python"]["fixture"], row["id"])


if __name__ == "__main__":
    unittest.main()
