"""eval/suite.py: the multi-task suite must be valid and its references must pass."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import ROOT

sys.path.insert(0, os.path.join(ROOT, "eval"))
import suite  # noqa: E402


class TestSuite(unittest.TestCase):
    def test_manifest_is_valid(self):
        self.assertEqual(suite.validate(), [])

    def test_extract_code_accepts_an_unfenced_program(self):
        # a model that writes the program as plain text still wrote a program:
        # refusing it scores a correct program as a language failure
        reply = "Here is the contract.\n\n  lang 1\n  program t\n\n" \
                "  enum R { A }\n\n  export rule decide(r: R): Verdict = Allow;\n"
        code = suite.base.extract_code(reply)
        self.assertTrue(code.startswith("lang 1"))
        self.assertIn("export rule decide", code)
        self.assertNotIn("Here is the contract", code)

    def test_extract_code_still_prefers_a_fenced_block(self):
        reply = "prose\n```clause\nlang 1\nprogram t\n```\nmore prose"
        self.assertEqual(suite.base.extract_code(reply), "lang 1\nprogram t\n")

    def test_extract_code_returns_none_for_prose(self):
        self.assertIsNone(suite.base.extract_code("I would write a contract here."))

    def test_every_tier_has_a_task(self):
        tiers = [t["tier"] for t in suite.tasks()]
        self.assertEqual(set(tiers), set(suite.TIERS))
        self.assertEqual(len(tiers), len(suite.tasks()))

    def test_every_task_states_the_request_shape_and_program_name(self):
        for t in suite.tasks():
            md = t["task_md"]
            # a spec is self-contained if it identifies the request type OR the `kind`
            # that discriminates it; requiring the former would forbid the neutralised
            # spec that tests whether the type-shape hint was doing the work
            self.assertTrue("record Request" in md or "enum Request" in md
                            or '"kind"' in md, t["id"])
            self.assertIn("`" + t["id"].replace("-", "_") + "`", md)

    def test_selftest_script_passes(self):
        p = subprocess.run([sys.executable, "eval/suite.py", "--selftest"],
                           cwd=ROOT, capture_output=True, text=True, timeout=300)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("has-sop-001", p.stdout)

    def test_frontier_copy_matches_the_single_task_eval(self):
        root = Path(ROOT)
        d = root / "eval" / "tasks" / "has-sop-001"
        self.assertEqual((d / "task.md").read_text(encoding="utf-8"),
                         (root / "eval" / "task.md").read_text(encoding="utf-8"))
        self.assertEqual((d / "solution.clause").read_text(encoding="utf-8"),
                         (root / "eval" / "solution.clause").read_text(encoding="utf-8"))
        self.assertEqual((d / "solution.py").read_text(encoding="utf-8"),
                         (root / "eval" / "solution.py").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((d / "fixtures.json").read_text(encoding="utf-8")),
                         json.loads((root / "eval" / "fixtures" / "verdicts.json")
                                    .read_text(encoding="utf-8")))

    def test_grader_catches_an_always_allow_solution(self):
        task = next(t for t in suite.tasks() if t["id"] == "seat-gate")
        mutant = ("lang 1\nprogram seat_gate\n\nrecord Request {\n  seat: Text,\n}\n\n"
                  "export rule decide(r: Request): Verdict = Allow;\n")
        with tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False) as fh:
            fh.write(mutant)
            path = Path(fh.name)
        try:
            failures, errors = suite.grade("clause", path, task["fixtures"])
            self.assertEqual(errors, [])
            self.assertTrue(failures, "an always-allow solution must fail the deny fixtures")
            self.assertTrue(any(f["expect"] == "deny" for f in failures))
        finally:
            os.unlink(path)

    def test_summarise_aggregates_results(self):
        rows = [
            {"task": "seat-gate", "tier": "smoke", "arm": "clause", "model": "m", "trial": 1,
             "passed": True, "turns": 1, "turns_to_green": 1, "tokens_to_green": 100,
             "diagnostics_initial": None},
            {"task": "seat-gate", "tier": "smoke", "arm": "clause", "model": "m", "trial": 2,
             "passed": True, "turns": 2, "turns_to_green": 2, "tokens_to_green": 200,
             "diagnostics_initial": 2},
            {"task": "ticket-router", "tier": "stretch", "arm": "clause", "model": "m", "trial": 1,
             "passed": False, "turns": 6, "turns_to_green": None, "tokens_to_green": None,
             "diagnostics_initial": 1},
        ]
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / "results.jsonl").write_text(
                "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            summary = suite.summarise(out)
        self.assertEqual(summary["trials"], 3)
        self.assertEqual(len(summary["groups"]), 2)
        overall = summary["overall"][0]
        self.assertEqual(overall["trials"], 3)
        self.assertEqual(overall["passed"], 2)
        self.assertEqual(overall["first_try_passes"], 1)
        self.assertEqual(overall["pass_rate"], round(2 / 3, 4))
        self.assertEqual(overall["by_tier"]["smoke"], {"passed": 2, "trials": 2})
        by_task = {g["task"]: g for g in summary["groups"]}
        self.assertEqual(by_task["seat-gate"]["first_try_rate"], 0.5)
        self.assertEqual(by_task["ticket-router"]["passed"], 0)
        ref = (Path(ROOT) / "eval" / "language-reference.md").read_bytes()
        self.assertEqual(summary["reference_bytes"], len(ref))
        self.assertEqual(summary["reference_sha256"], hashlib.sha256(ref).hexdigest())


if __name__ == "__main__":
    unittest.main()
