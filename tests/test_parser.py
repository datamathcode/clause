import unittest

from support import base, check_text, diags_of, ids_of, load_example

from clause.diag import DiagError, Source
from clause.parser import parse


class TestParser(unittest.TestCase):
    def test_minimal_program_parses(self):
        checked, _ = check_text(base())
        self.assertEqual(checked.rules["decide"].name, "decide")

    def test_example_parses(self):
        src = Source("examples/has-sop-001.clause", load_example("has-sop-001.clause"))
        program = parse(src)
        self.assertEqual(program.name, "has_sop_001")

    def test_missing_lang_header(self):
        self.assertIn("E1001", ids_of("program t\nexport rule decide(r: Int): Verdict = Allow;\n"))

    def test_a_qualified_variant_is_not_a_type(self):
        # the eval prior: `r: Request.Handoff` (a Rust-shaped guess)
        text = (base().replace("export rule decide(r: Req): Verdict =",
                               "rule pick(r: Request.Handoff): Verdict = Allow;\n"
                               "export rule decide(r: Req): Verdict =", 1)
                .replace("enum Req { One, Two }", "enum Request { Handoff, Other }\nenum Req { One, Two }"))
        d = diags_of(text)[0]
        self.assertEqual(d.id, "E1001")
        self.assertIn("is a variant, not a type", d.text)

    def test_a_lambda_parameter_takes_no_type(self):
        text = base().replace("One => Allow", "One => if any([1], |x: Int| x > 0) then Allow else Allow")
        d = diags_of(text)[0]
        self.assertEqual(d.id, "E1001")
        self.assertIn("lambda parameter takes no type", d.text)

    def test_let_is_only_inside_a_block(self):
        text = base().replace("One => Allow", "One => let x: Int = 1; Allow")
        d = diags_of(text)[0]
        self.assertEqual(d.id, "E1001")
        self.assertIn("`let` is only inside a block", d.text)

    def test_a_literal_is_not_a_pattern(self):
        # the eval prior: matching a Text with string literals
        text = base().replace("One => Allow, Two => Allow", '"question" => Allow, _ => Allow')
        d = diags_of(text)[0]
        self.assertEqual(d.id, "E1001")
        self.assertIn("a literal is not a pattern", d.text)

    def test_a_default_field_value_is_rejected_with_a_hint(self):
        text = base().replace("enum Req { One, Two }",
                              "enum Req { One, Two }\nrecord P { x: Int = 0 }")
        d = diags_of(text)[0]
        self.assertEqual(d.id, "E1001")
        self.assertIn("no default field value", d.text)

    def test_unsupported_lang_version_is_E1002(self):
        text = base().replace("lang 1", "lang 7", 1)
        d = diags_of(text)[0]
        self.assertEqual(d.id, "E1002")
        self.assertIn("lang 1", d.text)

    def test_chained_comparison_is_E1004(self):
        text = base("if (1 < 2 < 3) then Allow else Allow")
        self.assertEqual(ids_of(text), ["E1004"])

    def test_unexpected_character_is_E1001(self):
        text = base("Allow") + "\n@\n"
        self.assertEqual(ids_of(text), ["E1001"])

    def test_trailing_commas_and_newlines_are_tolerated(self):
        text = (
            "lang 1\nprogram t\n"
            "enum Req {\n  One,\n  Two,\n}\n"
            "export rule decide(r: Req): Verdict = match r {\n  One => Allow,\n  Two => Allow,\n};\n"
        )
        checked, _ = check_text(text)
        self.assertIn("decide", checked.rules)

    def test_match_scrutinee_accepts_block_free_identifier(self):
        # `match r {` must not read `r {` as a constructor literal
        checked, _ = check_text(base())
        self.assertTrue(checked.rules["decide"].node.body)

    def test_string_interpolation_parses(self):
        text = base('Allow')  # replaced below with an interpolation
        text = (
            "lang 1\nprogram t\n"
            "record R { name: Text }\n"
            "enum Req { One }\n"
            "rule mk(n: Text): R = R { name: \"hi {n}\" };\n"
            "export rule decide(r: Req): Verdict = Allow;\n"
        )
        checked, _ = check_text(text)
        self.assertIn("mk", checked.rules)

    def test_doc_comment_attaches_to_declaration(self):
        text = base(extra="/// the checker\nrule helper(): Int = 1;")
        checked, _ = check_text(text)
        self.assertEqual(checked.rules["helper"].node.doc, "the checker")


if __name__ == "__main__":
    unittest.main()
