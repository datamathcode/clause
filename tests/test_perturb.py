"""Evidence under perturbation: the eval's own claims must hold (GAPS.md G4)."""

import sys
import unittest
from pathlib import Path

from support import ROOT

sys.path.insert(0, str(Path(ROOT) / "eval"))
import perturb as P  # noqa: E402


class TestPerturbation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = P.run()

    def test_neutral_edits_move_no_verdict(self):
        self.assertEqual(self.summary["neutral_verdict_changes"], 0)

    def test_neutral_edits_raise_no_false_semantic_alarm(self):
        self.assertEqual(self.summary["neutral_false_semantic_alarms"], 0)

    def test_every_meaningful_edit_is_visible_to_the_diff(self):
        self.assertEqual(self.summary["meaningful_missed_by_diff"], [])
        self.assertEqual(self.summary["meaningful_diffed"], self.summary["meaningful_edits"])

    def test_the_refinement_drop_is_the_silent_edit(self):
        self.assertEqual(self.summary["silent_invalidations"], ["M05"])

    def test_a_reorder_moves_the_hash_but_not_the_semantics(self):
        row = [r for r in self.summary["rows"] if r["id"] == "N03"][0]
        self.assertTrue(row["hash_moved"])
        self.assertEqual(row["semantic_diff"],
                         {"added": [], "removed": [], "changed": []})


if __name__ == "__main__":
    unittest.main()
