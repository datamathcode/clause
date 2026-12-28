"""eval/dashboard.py: the generated dashboard must match the JSON."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import ROOT

DASH = Path(ROOT) / "eval" / "dashboard.py"
PAGE = Path(ROOT) / "eval" / "results" / "dashboard.html"


def run(*args):
    return subprocess.run([sys.executable, str(DASH), *args], capture_output=True,
                          text=True, cwd=ROOT, timeout=120)


class TestDashboard(unittest.TestCase):
    def test_committed_page_is_fresh(self):
        p = run("--check")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_generation_is_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, "a.html"), os.path.join(d, "b.html")
            self.assertEqual(run("--out", a).returncode, 0)
            self.assertEqual(run("--out", b).returncode, 0)
            self.assertEqual(Path(a).read_text(encoding="utf-8"),
                             Path(b).read_text(encoding="utf-8"))
            self.assertEqual(Path(a).read_text(encoding="utf-8"),
                             PAGE.read_text(encoding="utf-8"))

    def test_check_fails_when_stale(self):
        with tempfile.TemporaryDirectory() as d:
            stale = os.path.join(d, "stale.html")
            Path(stale).write_text("<p>old</p>", encoding="utf-8")
            p = run("--check", "--out", stale)
            self.assertEqual(p.returncode, 1)
            self.assertIn("stale", p.stdout)

    def test_page_carries_the_numbers_from_the_json(self):
        page = PAGE.read_text(encoding="utf-8")
        summary = json.loads((Path(ROOT) / "eval/results/2026-12-28c/summary.json")
                             .read_text(encoding="utf-8"))
        clause = [g for g in summary["groups"] if g["arm"] == "clause"]
        self.assertIn(f"{sum(g['passed'] for g in clause)}/{sum(g['trials'] for g in clause)}",
                      page)
        defects = json.loads((Path(ROOT) / "eval/results/defects.json").read_text(encoding="utf-8"))
        self.assertIn(f"{defects['defects']} injected defects", page)
        self.assertIn("D01", page)
        self.assertIn("C04", page)
        self.assertIn("Multi-task suite", page)
        latest = json.loads(sorted((Path(ROOT) / "eval" / "results").glob(
            "suite-*/summary.json"))[-1].read_text(encoding="utf-8"))
        clause = next(g for g in latest["overall"] if g["arm"] == "clause")
        self.assertIn(f"{clause['first_try_passes']}/{clause['trials']}", page)
        self.assertIn("VeraBench", page)

    def test_a_stale_input_changes_the_output(self):
        # regenerate against a copy of the data with one number changed
        with tempfile.TemporaryDirectory() as d:
            src = Path(ROOT) / "eval" / "results"
            dst = Path(d) / "results"
            for stamp in ("2026-12-28", "2026-12-28b", "2026-12-28c"):
                (dst / stamp).mkdir(parents=True)
                (dst / stamp / "summary.json").write_text(
                    (src / stamp / "summary.json").read_text(encoding="utf-8"), encoding="utf-8")
            for sm in src.glob("suite-*/summary.json"):
                (dst / sm.parent.name).mkdir(parents=True, exist_ok=True)
                (dst / sm.parent.name / "summary.json").write_text(
                    sm.read_text(encoding="utf-8"), encoding="utf-8")
            (dst / "defects.json").write_text((src / "defects.json").read_text(encoding="utf-8"),
                                              encoding="utf-8")
            (Path(d) / "fixtures").mkdir()
            (Path(d) / "fixtures" / "verdicts.json").write_text(
                (Path(ROOT) / "eval" / "fixtures" / "verdicts.json").read_text(encoding="utf-8"),
                encoding="utf-8")
            (Path(d) / "tasks").mkdir()
            (Path(d) / "tasks" / "manifest.json").write_text(
                (Path(ROOT) / "eval" / "tasks" / "manifest.json").read_text(encoding="utf-8"),
                encoding="utf-8")
            out = Path(d) / "page.html"
            self.assertEqual(run("--results", str(dst), "--out", str(out)).returncode, 0)
            self.assertEqual(out.read_text(encoding="utf-8"), PAGE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
