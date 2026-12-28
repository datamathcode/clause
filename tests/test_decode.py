import unittest

from support import check_text

from clause.decode import decode
from clause.diag import DiagError

PROG = """lang 1
program t

opaque type Name = Text(pat: "^[a-z]+$");

record Req { name: Name, n: Int }

export rule decide(r: Req): Verdict = Allow;
"""

ENUM_PROG = """lang 1
program t

enum Req { A, B { x: Int } }

export rule decide(r: Req): Verdict = Allow;
"""


def diag(prog, data):
    checked, _ = check_text(prog)
    try:
        decode(checked, data)
    except DiagError as exc:
        return exc.diagnostics[0]
    return None


class TestDecode(unittest.TestCase):
    def test_good_object_decodes(self):
        checked, _ = check_text(PROG)
        value = decode(checked, {"name": "abc", "n": 1})
        self.assertEqual(value.fields["name"], "abc")

    def test_missing_field_is_D1001(self):
        d = diag(PROG, {"n": 1})
        self.assertEqual(d.id, "D1001")
        self.assertEqual(d.path, "$.name")

    def test_wrong_json_type_is_D1002(self):
        d = diag(PROG, {"name": "abc", "n": "1"})
        self.assertEqual(d.id, "D1002")
        self.assertEqual(d.path, "$.n")

    def test_unknown_field_is_D1003(self):
        d = diag(PROG, {"name": "abc", "n": 1, "extra": 0})
        self.assertEqual(d.id, "D1003")
        self.assertEqual(d.found, {"field": "extra"})

    def test_refinement_failure_is_D1004(self):
        d = diag(PROG, {"name": "ABC", "n": 1})
        self.assertEqual(d.id, "D1004")

    def test_unknown_variant_is_D1005(self):
        d = diag(ENUM_PROG, {"kind": "C"})
        self.assertEqual(d.id, "D1005")
        self.assertEqual(d.expected, {"variants": ["A", "B"]})

    def test_enum_variant_decodes_with_kind(self):
        checked, _ = check_text(ENUM_PROG)
        value = decode(checked, {"kind": "B", "x": 3})
        self.assertEqual(value.variant, "B")
        self.assertEqual(value.fields["x"], 3)

    def test_enum_missing_kind_is_D1001(self):
        d = diag(ENUM_PROG, {"x": 3})
        self.assertEqual(d.id, "D1001")

    def test_enum_unknown_field_points_at_variant(self):
        d = diag(ENUM_PROG, {"kind": "B", "x": 3, "y": 4})
        self.assertEqual(d.id, "D1003")
        self.assertIn("B", d.text)

    def test_diagnostic_serialises_with_path(self):
        d = diag(PROG, {"n": 1})
        out = d.to_json()
        self.assertEqual(out["schema"], "diag/v1")
        self.assertEqual(out["path"], "$.name")


if __name__ == "__main__":
    unittest.main()
