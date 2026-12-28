import unittest

from support import SRC  # noqa: F401  (puts src on sys.path)

from clause.diag import Diagnostic, Source, order, render_text


class TestDiag(unittest.TestCase):
    def test_span_line_col_and_bytes(self):
        src = Source("f.clause", "lang 1\nprogram t\n")
        span = src.span(7, 10)  # "pro" on line 2
        self.assertEqual((span.line, span.col), (2, 1))
        self.assertEqual(src.text[span.cs:span.ce], "pro")
        self.assertEqual((span.start, span.end), (7, 10))

    def test_byte_offsets_count_utf8_bytes(self):
        src = Source("f.clause", "a\u00e9 b")  # e-acute is two bytes
        span = src.span(3, 4)  # the "b"
        self.assertEqual(span.start, 4)
        self.assertEqual(span.col, 4)

    def test_to_json_only_has_present_fields(self):
        d = Diagnostic(id="E1001", text="bad")
        self.assertEqual(d.to_json(),
                         {"schema": "diag/v1", "id": "E1001", "severity": "error", "text": "bad"})

    def test_to_json_full(self):
        src = Source("f.clause", "lang 1\n")
        d = Diagnostic(id="E2041", text="x", span=src.span(0, 4),
                       found={"field": "a"}, expected={"fields": ["b"]},
                       fix={"start_byte": 0, "end_byte": 4, "text": "b"})
        out = d.to_json()
        self.assertEqual(out["span"]["start_byte"], 0)
        self.assertEqual(out["span"]["line"], 1)
        self.assertEqual(out["fix"]["text"], "b")

    def test_order_is_by_file_then_start(self):
        src = Source("f.clause", "lang 1\nprogram t\n")
        a = Diagnostic(id="E2", text="b", span=src.span(10, 12))
        b = Diagnostic(id="E1", text="a", span=src.span(0, 4))
        self.assertEqual([d.id for d in order([a, b])], ["E1", "E2"])

    def test_render_text_draws_a_caret_line(self):
        src = Source("f.clause", "lang 1\nprogram t\n")
        d = Diagnostic(id="E2003", text="unknown type `Txet`", span=src.span(7, 11))
        out = render_text([d], {"f.clause": src})
        lines = out.splitlines()
        self.assertIn("f.clause:2:1: error E2003: unknown type `Txet`", lines[0])
        self.assertIn("prog", lines[1])
        self.assertIn("^", lines[2])


if __name__ == "__main__":
    unittest.main()
