"""`clause check --fix`: apply the machine fixes a diagnostic carries."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from support import EXAMPLES

from clause.cli import main


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class TestFix(unittest.TestCase):
    def _write(self, text):
        fh = tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False)
        fh.write(text)
        fh.close()
        return fh.name

    def test_fix_applies_unknown_type(self):
        path = self._write("lang 1\nprogram t\nrecord R { f: Txet }\n"
                           "export rule decide(r: R): Verdict = Allow;\n")
        try:
            code, _, err = run("check", path, "--fix")
            self.assertEqual(code, 0, err)
            with open(path, encoding="utf-8") as fh:
                self.assertIn("f: Text", fh.read())
        finally:
            os.unlink(path)

    def test_dry_run_prints_a_plan_and_does_not_write(self):
        original = ("lang 1\nprogram t\nrecord R { f: Txet }\n"
                    "export rule decide(r: R): Verdict = Allow;\n")
        path = self._write(original)
        try:
            code, out, _ = run("check", path, "--fix", "--dry-run")
            self.assertEqual(code, 0)
            plan = json.loads(out)
            self.assertEqual(plan["schema"], "fix/v1")
            self.assertEqual(plan["file"], path)
            self.assertEqual([e["id"] for e in plan["applied"]], ["E2003"])
            self.assertEqual(plan["applied"][0]["text"], "Text")
            self.assertEqual(plan["remaining"], [])
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), original)
        finally:
            os.unlink(path)

    def test_fix_keeps_the_parentheses_of_a_call(self):
        # regression: E2001's span used to cover the whole call, so applying its
        # fix turned `fooo()` into `foo` and ate the argument list
        path = self._write('lang 1\nprogram t\n'
                           'rule foo(): Text = "x";\n'
                           'rule bar(): Text = fooo();\n'
                           'export rule decide(r: Text): Verdict = Allow;\n')
        try:
            code, _, err = run("check", path, "--fix")
            self.assertEqual(code, 0, err)
            with open(path, encoding="utf-8") as fh:
                self.assertIn("foo();", fh.read())
        finally:
            os.unlink(path)

    def test_fix_keeps_the_fields_of_a_variant_ctor(self):
        # regression: an unknown variant-ctor name had the whole ctor span as its fix
        path = self._write("lang 1\nprogram t\n"
                           "enum E { Alpha { x: Text } }\n"
                           "rule mk(a: Text): E = Alpah { x: a };\n"
                           "export rule decide(r: Text): Verdict = Allow;\n")
        try:
            code, _, err = run("check", path, "--fix")
            self.assertEqual(code, 0, err)
            with open(path, encoding="utf-8") as fh:
                self.assertIn("Alpha { x: a }", fh.read())
        finally:
            os.unlink(path)

    def test_fix_applies_several_rounds_then_stops(self):
        path = self._write(
            'lang 1\nprogram t\n'
            'record R { name: Text }\n'
            'rule mk(a: Text): R = R { nmae: a };\n'
            'opaque type SeatId = Text(pat: "^[a-z]+$");\n'
            'rule sid(x: Text): Option<SeatId> = SeatId(x);\n'
            'export rule decide(r: R): Verdict = Allow;\n')
        try:
            code, _, err = run("check", path, "--fix")
            self.assertEqual(code, 0, err)
            with open(path, encoding="utf-8") as fh:
                body = fh.read()
            self.assertIn("name: a", body)
            self.assertIn("try SeatId(x)", body)
        finally:
            os.unlink(path)

    def test_no_fix_for_a_field_that_is_a_different_word(self):
        # R3: `action` is six edits from `action_taken` — a different field, not a
        # typo. A similarity ratio used to score this 0.67 and offer the rename.
        text = ("lang 1\nprogram t\nrecord R { action_taken: Text }\n"
                "rule mk(a: Text): R = R { action: a };\n"
                "export rule decide(r: R): Verdict = Allow;\n")
        path = self._write(text)
        try:
            code, _, err = run("check", path, "--fix")
            self.assertEqual(code, 3)
            self.assertIn("E2041", err)
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), text)
        finally:
            os.unlink(path)

    def test_no_fix_when_two_candidates_are_equally_close(self):
        # `x` is one edit from both `a` and `b`: the repair is not unambiguous.
        text = ("lang 1\nprogram t\nrecord R { a: Text, b: Text }\n"
                "rule mk(v: Text): R = R { x: v };\n"
                "export rule decide(r: R): Verdict = Allow;\n")
        path = self._write(text)
        try:
            code, _, err = run("check", path, "--fix")
            self.assertEqual(code, 3)
            self.assertIn("E2041", err)
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), text)
        finally:
            os.unlink(path)

    def test_fix_leaves_an_unfixable_error_alone(self):
        text = ("lang 1\nprogram t\nrecord R { name: Text, other: Text }\n"
                "rule mk(a: Text): R = R { name: a };\n"
                "export rule decide(r: R): Verdict = Allow;\n")
        path = self._write(text)
        try:
            code, out, err = run("check", path, "--fix")
            self.assertEqual(code, 3)
            self.assertIn("E2005", err)
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), text)
        finally:
            os.unlink(path)

    def test_fix_then_decides_the_request(self):
        path = self._write("lang 1\nprogram t\nrecord R { f: Txet }\n"
                           "export rule decide(r: R): Verdict = Allow;\n")
        try:
            code, out, err = run("check", path,
                                 os.path.join(EXAMPLES, "request-allow.json"), "--fix")
            self.assertEqual(code, 3)  # request JSON does not match this toy program
            self.assertTrue(err.strip())
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
