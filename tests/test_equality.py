import unittest

from support import check_text

from clause.decode import decode
from clause.eval import Evaluator

PROG = """lang 1
program t

record Point { x: Int, y: Int }

enum Req { A { p: Point }, B }

export rule decide(r: Req): Verdict =
  match r {
    A { p } => if p == Point { x: 1, y: 2 } then Allow else Deny { reasons: [Reason { clause: "c", text: "t", evidence: [] }] },
    B => Allow,
  };
"""


class TestEquality(unittest.TestCase):
    """`==` compares values structurally: records, enums, options and lists."""

    def _decide(self, data):
        checked, _ = check_text(PROG)
        return Evaluator(checked).decide(decode(checked, data))

    def test_record_equality(self):
        self.assertEqual(self._decide({"kind": "A", "p": {"x": 1, "y": 2}})["verdict"], "allow")

    def test_record_inequality(self):
        self.assertEqual(self._decide({"kind": "A", "p": {"x": 1, "y": 3}})["verdict"], "deny")

    def test_unit_variant_equality(self):
        prog = """lang 1
program t

enum Req { A, B }

export rule decide(r: Req): Verdict = if r == A then Allow else Deny { reasons: [Reason { clause: "c", text: "t", evidence: [] }] };
"""
        checked, _ = check_text(prog)
        ev = Evaluator(checked)
        self.assertEqual(ev.decide(decode(checked, {"kind": "A"}))["verdict"], "allow")
        self.assertEqual(ev.decide(decode(checked, {"kind": "B"}))["verdict"], "deny")

    def test_option_equality(self):
        prog = """lang 1
program t

enum Req { A { n: Int } }

export rule decide(r: Req): Verdict =
  match r {
    A { n } => if Some { value: n } == Some { value: 3 } then Allow
               else Deny { reasons: [Reason { clause: "c", text: "t", evidence: [] }] },
  };
"""
        checked, _ = check_text(prog)
        ev = Evaluator(checked)
        self.assertEqual(ev.decide(decode(checked, {"kind": "A", "n": 3}))["verdict"], "allow")
        self.assertEqual(ev.decide(decode(checked, {"kind": "A", "n": 4}))["verdict"], "deny")


if __name__ == "__main__":
    unittest.main()
