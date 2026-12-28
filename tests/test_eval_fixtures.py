import sys
import unittest
from pathlib import Path

from support import ROOT

sys.path.insert(0, str(Path(ROOT) / "eval"))
import run_eval as E  # noqa: E402


class TestEvalFixtures(unittest.TestCase):
    """The fixtures and both reference solutions must agree — otherwise the eval measures noise."""

    def test_clause_reference_solution_passes_every_fixture(self):
        failures, errors = E.grade("clause", E.EVAL / "solution.clause")
        self.assertEqual(failures, [])
        self.assertEqual(errors, [])

    def test_python_reference_solution_passes_every_fixture(self):
        failures, errors = E.grade("python", E.EVAL / "solution.py")
        self.assertEqual(failures, [])
        self.assertEqual(errors, [])

    def test_fixtures_cover_every_verdict(self):
        verdicts = {f["expect"] for f in E.FIXTURES}
        self.assertEqual(verdicts, {"allow", "needs_approval", "deny"})


if __name__ == "__main__":
    unittest.main()
