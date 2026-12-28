"""Effect rows (lang 2): the `approval` capability, E3013/E3014/E1005, migrate."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from clause.cli import main

APPROVAL = '''lang 2
program t

record R { n: Int }

export rule decide(r: R): Verdict [approval] =
  NeedsApproval { reason: Reason { clause: "needs", text: "human check", evidence: [] } };
'''

MISSING = '''lang 2
program t

record R { n: Int }

export rule decide(r: R): Verdict =
  NeedsApproval { reason: Reason { clause: "needs", text: "human check", evidence: [] } };
'''

CALL = '''lang 2
program t

record R { n: Int }

rule maybe(r: R): Verdict [approval] = Allow;

export rule decide(r: R): Verdict = maybe(r);
'''

LANG1_ROW = '''lang 1
program t

record R { n: Int }

export rule decide(r: R): Verdict [approval] = Allow;
'''

UNKNOWN = '''lang 2
program t

record R { n: Int }

export rule decide(r: R): Verdict [frobnicate] = Allow;
'''

LANG1_NEEDS = '''lang 1
program t

record R { n: Int }

export rule decide(r: R): Verdict =
  NeedsApproval { reason: Reason { clause: "needs", text: "human check", evidence: [] } };
'''


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class TestEffects(unittest.TestCase):
    def _write(self, text):
        fh = tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False)
        fh.write(text)
        fh.close()
        return fh.name

    def test_lang2_approval_rule_checks(self):
        path = self._write(APPROVAL)
        try:
            code, _, err = run("check", path)
            self.assertEqual(code, 0, err)
        finally:
            os.unlink(path)

    def test_lang2_approval_rule_evaluates_to_needs_approval(self):
        path = self._write(APPROVAL)
        req = self._write('{"n": 1}\n')
        try:
            code, out, _ = run("check", path, req)
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out)["verdict"], "needs_approval")
        finally:
            os.unlink(path)
            os.unlink(req)

    def test_needs_approval_without_the_effect_is_E3013(self):
        path = self._write(MISSING)
        try:
            code, _, err = run("check", path)
            self.assertEqual(code, 3)
            self.assertIn("E3013", err)
        finally:
            os.unlink(path)

    def test_calling_an_approval_rule_needs_the_effect(self):
        path = self._write(CALL)
        try:
            code, _, err = run("check", path)
            self.assertEqual(code, 3)
            self.assertIn("E3013", err)
        finally:
            os.unlink(path)

    def test_lang1_may_not_write_an_effect_row(self):
        path = self._write(LANG1_ROW)
        try:
            code, _, err = run("check", path)
            self.assertEqual(code, 3)
            self.assertIn("E1005", err)
        finally:
            os.unlink(path)

    def test_unknown_effect_is_E3014(self):
        path = self._write(UNKNOWN)
        try:
            code, _, err = run("check", path)
            self.assertEqual(code, 3)
            self.assertIn("E3014", err)
        finally:
            os.unlink(path)

    def test_lang1_programs_are_unaffected(self):
        path = self._write(LANG1_NEEDS)
        try:
            code, _, err = run("check", path)
            self.assertEqual(code, 0, err)
        finally:
            os.unlink(path)

    def test_fmt_keeps_the_effect_row_and_is_idempotent(self):
        path = self._write(APPROVAL)
        try:
            code, out, _ = run("fmt", path)
            self.assertEqual(code, 0)
            self.assertIn("[approval] =", out)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(out)
            code, _, _ = run("fmt", "--check", path)
            self.assertEqual(code, 0)
        finally:
            os.unlink(path)

    def test_check_fix_adds_the_missing_effect(self):
        path = self._write(MISSING)
        try:
            code, _, err = run("check", path, "--fix")
            self.assertEqual(code, 0, err)
            with open(path, encoding="utf-8") as fh:
                self.assertIn("[approval]", fh.read())
        finally:
            os.unlink(path)

    def test_migrate_rewrites_the_header_and_adds_the_effect(self):
        path = self._write(LANG1_NEEDS)
        try:
            code, _, err = run("migrate", path, "--to", "2")
            self.assertEqual(code, 0, err)
            with open(path, encoding="utf-8") as fh:
                body = fh.read()
            self.assertIn("lang 2", body)
            self.assertIn("[approval]", body)
            code, _, _ = run("check", path)
            self.assertEqual(code, 0)
        finally:
            os.unlink(path)

    def test_the_lang2_example_runs(self):
        example = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "examples", "change-approval.clause")
        fixtures = [("request-change-pending.json", 1, "needs_approval"),
                    ("request-change-reviewed.json", 0, "allow"),
                    ("request-change-self.json", 2, "deny")]
        for name, code_want, verdict in fixtures:
            req = os.path.join(os.path.dirname(example), name)
            code, out, err = run("check", example, req)
            self.assertEqual(code, code_want, f"{name}: {err}")
            self.assertEqual(json.loads(out)["verdict"], verdict)

    def test_migrate_converges_on_a_call_chain(self):
        path = self._write("""lang 1
program chain

record R { n: Int }

rule c(r: R): Verdict =
  NeedsApproval { reason: Reason { clause: "needs", text: "x", evidence: [] } };

rule b(r: R): Verdict = c(r);

rule a(r: R): Verdict = b(r);

export rule decide(r: R): Verdict = a(r);
""")
        try:
            code, _, err = run("migrate", path, "--to", "2")
            self.assertEqual(code, 0, err)
            with open(path, encoding="utf-8") as fh:
                body = fh.read()
            self.assertEqual(body.count("[approval]"), 4, body)
            self.assertEqual(run("check", path)[0], 0)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
