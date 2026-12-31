"""Typed holes: `_` in expression position, `clause holes`, `clause fill`."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from clause.cli import main

HOLE_PROG = ("lang 1\nprogram t\nrecord R { n: Int }\n"
             "export rule decide(r: R): Verdict =\n"
             "  if _ then Allow else Allow;\n")

TWO_HOLE_PROG = ("lang 1\nprogram t\nrecord R { n: Int }\n"
                 "export rule decide(r: R): Verdict =\n"
                 "  if _ then _ else Allow;\n")


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class TestHoles(unittest.TestCase):
    def _write(self, text):
        fh = tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False)
        fh.write(text)
        fh.close()
        return fh.name

    def test_holes_text_lists_id_goal_and_position(self):
        path = self._write(HOLE_PROG)
        try:
            code, out, _ = run("holes", path)
            self.assertEqual(code, 0)
            self.assertIn("h1", out)
            self.assertIn("Bool", out)
            self.assertIn("5:6", out)
        finally:
            os.unlink(path)

    def test_holes_json_shape(self):
        path = self._write(TWO_HOLE_PROG)
        try:
            code, out, _ = run("holes", path, "--json")
            self.assertEqual(code, 0)
            doc = json.loads(out)
            self.assertEqual(doc["schema"], "holes/v1")
            self.assertEqual(doc["lang"], 1)
            self.assertEqual([h["id"] for h in doc["holes"]], ["h1", "h2"])
            self.assertEqual([h["goal"] for h in doc["holes"]], ["Bool", "Verdict"])
            self.assertEqual(doc["holes"][0]["span"]["line"], 5)
        finally:
            os.unlink(path)

    def test_no_holes(self):
        path = self._write("lang 1\nprogram t\nrecord R { n: Int }\n"
                           "export rule decide(r: R): Verdict = Allow;\n")
        try:
            code, out, _ = run("holes", path, "--json")
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["holes"], [])
            code, out, _ = run("holes", path)
            self.assertEqual(out.strip(), "no holes")
        finally:
            os.unlink(path)

    def test_check_with_a_hole_passes_without_a_request(self):
        path = self._write(HOLE_PROG)
        try:
            code, out, err = run("check", path)
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            self.assertEqual(err, "")
        finally:
            os.unlink(path)

    def test_check_refuses_to_evaluate_a_program_with_holes(self):
        path = self._write(HOLE_PROG)
        req = self._write('{"n": 1}\n')
        try:
            code, _, err = run("check", path, req)
            self.assertEqual(code, 3)
            diags = json.loads(err)["diagnostics"]
            self.assertEqual(diags[0]["id"], "E3012")
        finally:
            os.unlink(path)
            os.unlink(req)

    def test_a_hole_with_no_expected_type_is_E3011(self):
        path = self._write("lang 1\nprogram t\nrecord R { n: Int }\n"
                           "export rule decide(r: R): Verdict =\n"
                           "  { let x = _; Allow };\n")
        try:
            code, _, err = run("check", path)
            self.assertEqual(code, 3)
            self.assertIn("E3011", err)
        finally:
            os.unlink(path)

    def test_fill_replaces_the_hole_and_writes(self):
        path = self._write(HOLE_PROG)
        try:
            code, _, err = run("fill", path, "h1", "r.n > 0")
            self.assertEqual(code, 0, err)
            with open(path, encoding="utf-8") as fh:
                body = fh.read()
            self.assertIn("if r.n > 0 then", body)
            self.assertNotIn("_", body)
            code, out, _ = run("holes", path)
            self.assertEqual(out.strip(), "no holes")
        finally:
            os.unlink(path)

    def test_fill_rejects_an_ill_typed_expression_and_leaves_the_file(self):
        path = self._write(HOLE_PROG)
        try:
            code, _, err = run("fill", path, "h1", "r.n")
            self.assertEqual(code, 3)
            self.assertIn("E3001", err)
            with open(path, encoding="utf-8") as fh:
                self.assertIn("_", fh.read())
        finally:
            os.unlink(path)

    def test_fill_rejects_an_unknown_hole_id(self):
        path = self._write(HOLE_PROG)
        try:
            code, _, err = run("fill", path, "h9", "true")
            self.assertEqual(code, 3)
            self.assertIn("no hole", err)
        finally:
            os.unlink(path)

    def test_fmt_prints_a_hole_as_underscore(self):
        path = self._write(HOLE_PROG)
        try:
            code, out, _ = run("fmt", path)
            self.assertEqual(code, 0)
            self.assertIn("if _ then Allow else Allow;", out)
            code, out2, _ = run("fmt", path)
            self.assertEqual(out, out2)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
