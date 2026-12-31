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
        body = json.loads(out)
        self.assertEqual(body["verdict"], "allow")
        self.assertEqual(body["reasons"], [])
        self.assertEqual(sorted(body["proof"]), ["checker", "contract", "contract_sha256",
                                                 "lang", "request_sha256"])

    def test_proof_names_the_contract_and_the_request(self):
        import hashlib

        code, out, _ = run("check", EXAMPLE, req("request-deny.json"))
        self.assertEqual(code, 2)
        proof = json.loads(out)["proof"]
        with open(EXAMPLE, "rb") as fh:
            self.assertEqual(proof["contract_sha256"], hashlib.sha256(fh.read()).hexdigest())
        with open(req("request-deny.json"), "rb") as fh:
            self.assertEqual(proof["request_sha256"], hashlib.sha256(fh.read()).hexdigest())
        self.assertEqual(proof["contract"], "has_sop_001")
        self.assertEqual(proof["lang"], 1)

    def test_a_changed_contract_changes_the_proof(self):
        import hashlib
        import tempfile

        with open(EXAMPLE, encoding="utf-8") as fh:
            body = fh.read()
        with tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False) as fh:
            fh.write(body + "\n// a comment changes the file\n")
            path = fh.name
        try:
            code, out, _ = run("check", path, req("request-allow.json"))
            self.assertEqual(code, 0)
            proof = json.loads(out)["proof"]
            with open(path, "rb") as fh:
                self.assertEqual(proof["contract_sha256"], hashlib.sha256(fh.read()).hexdigest())
            self.assertNotEqual(proof["contract_sha256"],
                                json.loads(run("check", EXAMPLE, req("request-allow.json"))[1])["proof"]["contract_sha256"])
        finally:
            os.unlink(path)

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
        payload = json.loads(err)
        self.assertEqual(payload["schema"], "diags/v1")
        diags = payload["diagnostics"]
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

    def test_diagnostics_stream_is_a_diags_v1_envelope(self):
        code, out, err = run("check", EXAMPLE, req("request-unknown-field.json"))
        self.assertEqual(code, 3)
        payload = json.loads(err)
        self.assertEqual(payload["schema"], "diags/v1")
        self.assertEqual(payload["total"], 1)
        self.assertFalse(payload["truncated"])
        self.assertEqual(len(payload["diagnostics"]), 1)

    def test_diagnostics_are_capped_at_ten_per_file(self):
        import tempfile

        fields = "".join(f"  f{i}: Tz{i},\n" for i in range(12))
        with tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False) as fh:
            fh.write("lang 1\nprogram many\nrecord R {\n" + fields + "}\n"
                     "export rule decide(r: R): Verdict = Allow;\n")
            path = fh.name
        try:
            code, out, err = run("check", path)
            self.assertEqual(code, 3)
            payload = json.loads(err)
            self.assertEqual(payload["total"], 12)
            self.assertTrue(payload["truncated"])
            self.assertEqual(len(payload["diagnostics"]), 10)

            plan_code, plan_out, _ = run("check", path, "--fix", "--dry-run")
            self.assertEqual(plan_code, 3)
            self.assertEqual(len(json.loads(plan_out)["remaining"]), 12)
        finally:
            os.unlink(path)

    def test_bom_and_crlf_are_accepted(self):
        import tempfile

        text = "\ufefflang 1\r\nprogram t\r\n\r\n" \
               "export rule decide(r: Int): Verdict = Allow;\r\n"
        with tempfile.NamedTemporaryFile("wb", suffix=".clause", delete=False) as fh:
            fh.write(text.encode("utf-8"))
            path = fh.name
        try:
            code, out, err = run("check", path)
            self.assertEqual(code, 0, err)
        finally:
            os.unlink(path)

    def test_version(self):
        code, out, err = run("version")
        self.assertEqual(code, 0)
        self.assertIn("clause", out)


if __name__ == "__main__":
    unittest.main()
