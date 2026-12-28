"""`clause fmt` and `clause diff`: canonical form and semantic comparison."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from support import EXAMPLES

from clause.cli import main

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "eval" / "solution.clause"
EXAMPLE = os.path.join(EXAMPLES, "has-sop-001.clause")


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class TestFmt(unittest.TestCase):
    def _fmt(self, text):
        with tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False) as fh:
            fh.write(text)
            path = fh.name
        try:
            code, out, _ = run("fmt", path)
            self.assertEqual(code, 0)
            return out
        finally:
            os.unlink(path)

    def test_idempotent_on_reference(self):
        text = REFERENCE.read_text()
        once = self._fmt(text)
        twice = self._fmt(once)
        self.assertEqual(once, twice)

    def test_idempotent_on_example(self):
        text = Path(EXAMPLE).read_text()
        once = self._fmt(text)
        self.assertEqual(once, self._fmt(once))

    def test_check_passes_on_canonical(self):
        text = self._fmt(REFERENCE.read_text())
        with tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False) as fh:
            fh.write(text)
            path = fh.name
        try:
            code, _, _ = run("fmt", "--check", path)
            self.assertEqual(code, 0)
        finally:
            os.unlink(path)

    def test_check_fails_on_non_canonical(self):
        # the reference as written is not in canonical form (trailing commas, etc.)
        code, _, err = run("fmt", "--check", str(REFERENCE))
        self.assertEqual(code, 1)
        self.assertIn("not in canonical form", err)

    def test_in_place_writes_canonical(self):
        with tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False) as fh:
            fh.write("lang 1\nprogram t\nrecord R { f: Text, }\n")
            path = fh.name
        try:
            code, _, _ = run("fmt", "--in-place", path)
            self.assertEqual(code, 0)
            body = Path(path).read_text()
            self.assertNotIn(", }", body)  # trailing comma dropped
            self.assertNotIn(",\n}", body)
            # now canonical
            self.assertEqual(run("fmt", "--check", path)[0], 0)
        finally:
            os.unlink(path)

    def test_fmt_reports_parse_errors(self):
        # fmt parses but does not type-check, so use a syntax error
        with tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False) as fh:
            fh.write("lang 1\nprogram t\nrecord R { f: }\n")
            path = fh.name
        try:
            code, _, err = run("fmt", path)
            self.assertEqual(code, 3)
            self.assertTrue(err.strip())
        finally:
            os.unlink(path)


class TestDiff(unittest.TestCase):
    def test_identical_files_have_no_diff(self):
        code, out, _ = run("diff", str(REFERENCE), str(REFERENCE))
        self.assertEqual(code, 0)
        self.assertIn("No semantic differences", out)

    def test_reformatting_is_not_a_semantic_change(self):
        canonical = self._fmt(REFERENCE.read_text())
        with tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False) as fh:
            fh.write(canonical)
            path = fh.name
        try:
            code, out, _ = run("diff", str(REFERENCE), path)
            self.assertEqual(code, 0)
            self.assertIn("No semantic differences", out)
        finally:
            os.unlink(path)

    def test_changed_declaration_is_reported(self):
        text = REFERENCE.read_text().replace("risk_class: RiskId", "risk_class: Text", 1)
        with tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False) as fh:
            fh.write(text)
            path = fh.name
        try:
            code, out, _ = run("diff", str(REFERENCE), path)
            self.assertEqual(code, 1)
            self.assertIn("Changed:", out)
        finally:
            os.unlink(path)

    def test_added_and_removed_declarations(self):
        base = "lang 1\nprogram t\nrecord A { f: Text }\nrecord B { g: Text }\n"
        changed = "lang 1\nprogram t\nrecord A { f: Text }\nrecord C { h: Text }\n"
        with (tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False) as f1,
              tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False) as f2):
            f1.write(base)
            f2.write(changed)
            p1, p2 = f1.name, f2.name
        try:
            code, out, _ = run("diff", p1, p2)
            self.assertEqual(code, 1)
            self.assertIn("Removed: B", out)
            self.assertIn("Added: C", out)
        finally:
            os.unlink(p1)
            os.unlink(p2)

    def _fmt(self, text):
        with tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False) as fh:
            fh.write(text)
            path = fh.name
        try:
            code, out, _ = run("fmt", path)
            self.assertEqual(code, 0)
            return out
        finally:
            os.unlink(path)


CANONICAL = ROOT / "examples" / "canonical"
PAIRS = [(Path(EXAMPLE), CANONICAL / "has-sop-001.clause"),
         (REFERENCE, CANONICAL / "solution.clause"),
         (Path(EXAMPLES) / "change-approval.clause", CANONICAL / "change-approval.clause")]


class TestCanonicalCopies(unittest.TestCase):
    """The comment-free copies that CI gates on must stay canonical and in step."""

    def test_the_expected_copies_exist(self):
        self.assertEqual(sorted(p.name for p in CANONICAL.glob("*.clause")),
                         ["change-approval.clause", "has-sop-001.clause", "solution.clause"])

    def test_copies_are_canonical(self):
        for copy in sorted(CANONICAL.glob("*.clause")):
            code, _, err = run("fmt", "--check", str(copy))
            self.assertEqual(code, 0, f"{copy.name}: {err}")

    def test_copies_match_fmt_of_their_source(self):
        for src, copy in PAIRS:
            code, out, _ = run("fmt", str(src))
            self.assertEqual(code, 0)
            self.assertEqual(out, copy.read_text(encoding="utf-8"), copy.name)

    def test_copies_are_semantically_identical_to_their_source(self):
        for src, copy in PAIRS:
            code, out, _ = run("diff", str(src), str(copy))
            self.assertEqual(code, 0)
            self.assertIn("No semantic differences", out)


class TestPrinterEdgeCases(unittest.TestCase):
    def test_empty_list_is_inline(self):
        text = ("lang 1\nprogram t\nrecord R { xs: List<Text> }\n"
                "const xs: List<Text> = [];\n"
                "export rule decide(r: R): Verdict = Allow;\n")
        with tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False) as fh:
            fh.write(text)
            path = fh.name
        try:
            code, out, _ = run("fmt", path)
            self.assertEqual(code, 0)
            self.assertIn("= [];", out)
            self.assertNotIn("[\n", out)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
