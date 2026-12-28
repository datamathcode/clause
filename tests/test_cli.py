import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout

from support import EXAMPLES

from clause.cli import main


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


EXAMPLE = os.path.join(EXAMPLES, "has-sop-001.clause")


def req(name):
    return os.path.join(EXAMPLES, name)


class TestCli(unittest.TestCase):
    def test_check_alone_passes(self):
        code, out, err = run("check", EXAMPLE)
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")

    def test_allow(self):
        code, out, err = run("check", EXAMPLE, req("request-allow.json"))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"verdict": "allow", "reasons": []})

    def test_deny(self):
        code, out, err = run("check", EXAMPLE, req("request-deny.json"))
        self.assertEqual(code, 2)
        body = json.loads(out)
        self.assertEqual(body["verdict"], "deny")
        self.assertEqual(body["reasons"][0]["clause"], "handoff-from")

    def test_needs_approval(self):
        code, out, err = run("check", EXAMPLE, req("request-approval.json"))
        self.assertEqual(code, 1)
        body = json.loads(out)
        self.assertEqual(body["verdict"], "needs_approval")
        self.assertEqual(body["reasons"][0]["clause"], "change-approval")

    def test_unknown_field_is_exit_3_and_diag_on_stderr(self):
        code, out, err = run("check", EXAMPLE, req("request-unknown-field.json"))
        self.assertEqual(code, 3)
        self.assertEqual(out, "")
        diags = json.loads(err)
        self.assertEqual(diags[0]["id"], "D1003")
        self.assertEqual(diags[0]["schema"], "diag/v1")

    def test_text_format_renders_a_caret(self):
        code, out, err = run("check", EXAMPLE, req("request-unknown-field.json"), "--format", "text")
        self.assertEqual(code, 3)
        self.assertIn("error D1003", err)

    def test_compile_error_renders_source_line(self):
        import tempfile

        with tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False) as fh:
            fh.write("lang 1\nprogram t\nrecord R { f: Txet }\n"
                     "export rule decide(r: R): Verdict = Allow;\n")
            path = fh.name
        try:
            code, out, err = run("check", path, "--format", "text")
            self.assertEqual(code, 3)
            self.assertIn("E2003", err)
            self.assertIn("Txet", err)
        finally:
            os.unlink(path)

    def test_missing_file_is_exit_3(self):
        code, out, err = run("check", os.path.join(EXAMPLES, "no-such.clause"))
        self.assertEqual(code, 3)

    def test_version(self):
        code, out, err = run("version")
        self.assertEqual(code, 0)
        self.assertIn("clause", out)


if __name__ == "__main__":
    unittest.main()
