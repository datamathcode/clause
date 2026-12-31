"""`clause reference` and `clause errors`: the language, emitted as data."""

import io
import json
import re
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from support import ROOT

from clause import __version__
from clause.cli import main
from clause.reference import reference

SRC = Path(ROOT) / "src" / "clause"
CODE_PATTERN = re.compile(r'"(E\d{4}|D\d{4}|W\d{4})"')


def run(*argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(list(argv))
    return code, out.getvalue()


class TestReference(unittest.TestCase):
    def test_reference_json_shape(self):
        code, out = run("reference", "--json")
        self.assertEqual(code, 0)
        doc = json.loads(out)
        self.assertEqual(doc["schema"], "reference/v1")
        self.assertEqual(doc["lang"], 2)
        self.assertEqual(doc["langs"], [1, 2])
        self.assertEqual(doc["checker"], __version__)
        self.assertEqual(doc["entry"], "export rule decide(r: <RequestType>): Verdict")
        self.assertEqual(doc["exit_codes"], {"0": "allow", "1": "needs_approval",
                                             "2": "deny", "3": "diagnostics"})
        self.assertEqual(doc["refinements"], ["pat", "min", "max", "nonempty"])
        self.assertEqual(doc["effects"], ["approval"])
        self.assertIn("enum Verdict", doc["prelude"])
        self.assertEqual(len(doc["builtins"]), 9)
        self.assertEqual(len(doc["errors"]), 40)

    def test_errors_json_matches_the_reference_section(self):
        code, out = run("errors", "--json")
        self.assertEqual(code, 0)
        doc = json.loads(out)
        self.assertEqual(doc["schema"], "errors/v1")
        self.assertEqual(doc["lang"], 2)
        self.assertEqual(doc["checker"], __version__)
        self.assertEqual(doc["errors"], reference()["errors"])

    def test_ids_are_unique_and_well_formed(self):
        ids = [e["id"] for e in reference()["errors"]]
        self.assertEqual(len(ids), len(set(ids)))
        for code in ids:
            self.assertRegex(code, r"^[EDW]\d{4}$")

    def test_registry_matches_the_codes_the_compiler_raises(self):
        found = set()
        for path in SRC.glob("*.py"):
            found |= set(CODE_PATTERN.findall(path.read_text(encoding="utf-8")))
        self.assertEqual(found, {e["id"] for e in reference()["errors"]})

    def test_builtin_catalogue_is_the_closed_list(self):
        names = [b["name"] for b in reference()["builtins"]]
        self.assertEqual(set(names), {"len", "contains", "all", "any", "find",
                                      "filter", "map", "starts_with", "ends_with"})

    def test_fixable_codes_are_the_documented_set(self):
        fixable = {e["id"] for e in reference()["errors"] if e["fix"]}
        self.assertEqual(fixable, {"E2001", "E2003", "E2007", "E2041", "E3006", "E3013"})

    def test_reference_fits_a_small_token_budget(self):
        # the whole language as data must fit a prompt with room to spare
        size = len(json.dumps(reference(), ensure_ascii=False))
        self.assertLess(size, 6000, f"reference is {size} chars; keep it under 6000")

    def test_text_output_is_human_readable(self):
        code, out = run("reference")
        self.assertEqual(code, 0)
        self.assertIn("lang 1", out)
        self.assertIn("export rule decide", out)
        code, out = run("errors")
        self.assertEqual(code, 0)
        self.assertIn("E2041", out)
        self.assertIn("fixable", out)


if __name__ == "__main__":
    unittest.main()
