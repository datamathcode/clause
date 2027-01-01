import unittest

from support import base, check_text, diags_of, ids_of

from clause.decode import decode
from clause.eval import Evaluator

PROG = """lang 1
program t

opaque type Name = Text(pat: "^[a-z]+$");

record Pair { a: Text, b: Int }

enum Req { One { n: Int }, Two }

rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };

export rule decide(r: Req): Verdict =
  match r { One { n } => Allow, Two => Allow };
"""


def with_body(old: str, new: str) -> str:
    assert old in PROG, old
    return PROG.replace(old, new)


class TestNames(unittest.TestCase):
    def test_unknown_field_has_fix(self):
        ds = diags_of(with_body("Pair { a: a, b: b }", "Pair { a: a, bb: b }"))
        d = [x for x in ds if x.id == "E2041"][0]
        self.assertEqual(d.found, {"field": "bb"})
        self.assertIn("b", d.expected["fields"])
        self.assertEqual(d.fix["text"], "b")

    def test_missing_field(self):
        ds = diags_of(with_body("Pair { a: a, b: b }", "Pair { a: a }"))
        d = [x for x in ds if x.id == "E2005"][0]
        self.assertEqual(d.expected, {"missing": ["b"]})

    def test_a_typo_reports_one_diagnostic_not_two(self):
        # R1: the unknown field is the defect; a derived "missing field" is not reported
        ds = diags_of(with_body("Pair { a: a, b: b }", "Pair { a: a, bb: b }"))
        self.assertEqual([d.id for d in ds], ["E2041"])

    def test_duplicate_field(self):
        ds = diags_of(with_body("Pair { a: a, b: b }", "Pair { a: a, b: b, b: b }"))
        self.assertIn("E2004", [x.id for x in ds])

    def test_unknown_variant(self):
        ds = diags_of(with_body("One { n } => Allow", "Three => Allow"))
        self.assertIn("E2007", [x.id for x in ds])

    def test_reserved_declaration_is_E2006(self):
        text = base(extra="record Verdict { x: Int }")
        self.assertIn("E2006", ids_of(text))

    def test_binding_a_constructor_name_is_E2006(self):
        text = PROG.replace("rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
                            "rule mk(a: Text, b: Int): Pair = { let Allow: Int = 1; Pair { a: a, b: b } };")
        self.assertIn("E2006", ids_of(text))

    def test_no_shadowing(self):
        text = PROG.replace("rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
                            "rule mk(a: Text, b: Int): Pair = { let a: Int = 1; Pair { a: a, b: b } };")
        self.assertIn("E2002", ids_of(text))

    def test_duplicate_declaration(self):
        text = base(extra="rule helper(): Int = 1;\nrule helper(): Int = 2;")
        self.assertIn("E2002", ids_of(text))

    def test_unknown_type_has_fix(self):
        text = base(extra="record R { f: Txet }")
        ds = diags_of(text)
        d = [x for x in ds if x.id == "E2003"][0]
        self.assertEqual(d.fix["text"], "Text")


class TestTypes(unittest.TestCase):
    def test_mismatch(self):
        ds = diags_of(with_body("Pair { a: a, b: b }", "Pair { a: b, b: b }"))
        d = [x for x in ds if x.id == "E3001"][0]
        self.assertEqual(d.expected, {"type": "Text"})
        self.assertEqual(d.found, {"type": "Int"})

    def test_brands_do_not_compare_to_text(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };\n"
            "rule is_h6(id: Name): Bool = id == \"h6\";")
        self.assertIn("E3001", ids_of(text))

    def test_brand_interpolation_is_allowed(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };\n"
            "rule show(n: Name): Text = \"id {n}\";")
        self.assertEqual(ids_of(text), [])

    def test_brand_constructor_needs_literal(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };\n"
            "rule as_name(a: Text): Name = Name(a);")
        ds = diags_of(text)
        d = [x for x in ds if x.id == "E3006"][0]
        self.assertEqual(d.fix["text"], "try Name(a)")

    def test_try_brand_returns_option(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };\n"
            "rule as_name(a: Text): Option<Name> = try Name(a);")
        self.assertEqual(ids_of(text), [])

    def test_try_on_non_brand_is_E3010(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };\n"
            "rule as_text(a: Text): Option<Text> = try Text(a);")
        self.assertIn("E3010", ids_of(text))

    def test_refinement_rejects_bad_literal(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "const bad: Name = Name(\"Not Lower\");\n"
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };")
        self.assertIn("E3005", ids_of(text))

    def test_empty_deny_is_E3007(self):
        text = base("Deny { reasons: [] }")
        self.assertIn("E3007", ids_of(text))

    def test_nonempty_deny_accepts_one_reason(self):
        text = base('Deny { reasons: [Reason { clause: "c", text: "t", evidence: [] }] }')
        self.assertEqual(ids_of(text), [])

    def test_unknown_field_in_reason_has_fix(self):
        text = base('Deny { reasons: [Reason { clause: "c", text: "t", evidnce: [] }] }')
        ds = diags_of(text)
        d = [x for x in ds if x.id == "E2041"][0]
        self.assertEqual(d.fix["text"], "evidence")

    def test_unknown_refinement(self):
        text = base(extra="record R { f: Text(pattern: \"x\") }")
        self.assertIn("E3005", ids_of(text))

    def test_empty_list_needs_expected_type(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };\n"
            "rule empty(): Int = len([]);")
        self.assertIn("E3004", ids_of(text))


class TestMatch(unittest.TestCase):
    def test_non_exhaustive(self):
        ds = diags_of(with_body("One { n } => Allow, Two => Allow", "One { n } => Allow"))
        d = [x for x in ds if x.id == "E4001"][0]
        self.assertEqual(d.expected, {"variants": ["Two"]})

    def test_wildcard_makes_it_exhaustive(self):
        text = with_body("One { n } => Allow, Two => Allow", "_ => Allow")
        self.assertEqual(ids_of(text), [])

    def test_unreachable_arm_is_a_warning(self):
        text = with_body("One { n } => Allow, Two => Allow", "_ => Allow, One { n } => Allow")
        checked, _ = check_text(text)
        self.assertIn("W4002", [w.id for w in checked.warnings])
        self.assertEqual(ids_of(text), [])

    def test_match_on_text_is_E4002(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };\n"
            "rule pick(a: Text): Verdict = match a { _ => Allow };")
        self.assertIn("E4002", ids_of(text))

    def test_pattern_missing_field(self):
        ds = diags_of(with_body("One { n } => Allow", "One { } => Allow"))
        self.assertIn("E2005", [d.id for d in ds])

    def test_arm_body_ending_in_a_brace_needs_no_comma(self):
        text = base('match r { One => Deny { reasons: [Reason { clause: "c", text: "t", evidence: [] }] } Two => Allow }')
        self.assertEqual(ids_of(text), [])

    def test_block_tolerates_a_trailing_semicolon(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = { let z: Int = 1; Pair { a: a, b: b }; };")
        self.assertEqual(ids_of(text), [])

    def test_unknown_pattern_field_does_not_cascade(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };\n"
            "rule pick(o: Option<Pair>): Verdict = match o { None => Allow, Some { nope: x } => Allow };")
        ds = diags_of(text)
        self.assertEqual([d.id for d in ds], ["E2041"])

    def test_some_destructured_as_the_whole_record_says_so(self):
        # the eval prior: models write Some { approver: ap, ... } for Option<Approval>
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };\n"
            "rule pick(o: Option<Pair>): Verdict = match o { None => Allow, Some { a: x, b: y } => Allow };")
        ds = diags_of(text)
        d = [x for x in ds if x.id == "E2041"][0]
        self.assertEqual(d.found, {"field": "a"})
        self.assertEqual(d.expected, {"fields": ["value"]})
        self.assertIn("Some { value: x }", d.text)

    def test_unknown_field_on_a_record_gets_no_some_hint(self):
        ds = diags_of(with_body("Pair { a: a, b: b }", "Pair { a: a, bb: b }"))
        d = [x for x in ds if x.id == "E2041"][0]
        self.assertNotIn("Some", d.text)


class TestStructure(unittest.TestCase):
    def test_decide_must_be_exported(self):
        text = "lang 1\nprogram t\nenum Req { One }\nrule decide(r: Req): Verdict = Allow;\n"
        self.assertIn("E3008", ids_of(text))

    def test_decide_must_return_verdict(self):
        text = "lang 1\nprogram t\nenum Req { One }\nexport rule decide(r: Req): Int = 1;\n"
        self.assertIn("E3008", ids_of(text))

    def test_decide_takes_one_parameter(self):
        text = "lang 1\nprogram t\nenum Req { One }\nexport rule decide(): Verdict = Allow;\n"
        self.assertIn("E3008", ids_of(text))

    def test_type_cycle_is_E5001(self):
        text = (
            "lang 1\nprogram t\n"
            "record A { b: B }\n"
            "record B { a: A }\n"
            "export rule decide(r: A): Verdict = Allow;\n"
        )
        self.assertIn("E5001", ids_of(text))

    def test_rule_recursion_is_E5002(self):
        text = (
            "lang 1\nprogram t\n"
            "enum Req { One }\n"
            "rule f(n: Int): Int = f(n);\n"
            "export rule decide(r: Req): Verdict = Allow;\n"
        )
        self.assertIn("E5002", ids_of(text))

    def test_mutual_recursion_is_E5002(self):
        text = (
            "lang 1\nprogram t\n"
            "enum Req { One }\n"
            "rule f(n: Int): Int = g(n);\n"
            "rule g(n: Int): Int = f(n);\n"
            "export rule decide(r: Req): Verdict = Allow;\n"
        )
        self.assertIn("E5002", ids_of(text))

    def test_unused_binding_is_a_warning(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = { let z: Int = 1; Pair { a: a, b: b } };")
        checked, _ = check_text(text)
        self.assertIn("W2001", [w.id for w in checked.warnings])

    def test_underscore_prefixed_binding_is_not_warned(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = { let _z: Int = 1; Pair { a: a, b: b } };")
        checked, _ = check_text(text)
        self.assertEqual([w.id for w in checked.warnings], [])


class TestBuiltins(unittest.TestCase):
    def test_builtin_arity(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };\n"
            "rule n(xs: List<Text>): Int = len(xs, xs);")
        self.assertIn("E3002", ids_of(text))

    def test_len_accepts_text(self):
        text = base(extra="rule n(s: Text): Int = len(s);")
        self.assertEqual(ids_of(text), [])

    def test_len_does_not_forget_a_brand(self):
        # T2: a brand never forgets to Text, so len(SeatId) is still E3001
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };\n"
            "rule n(s: Name): Int = len(s);")
        self.assertIn("E3001", ids_of(text))

    def test_len_of_text_counts_code_points(self):
        prog = ("lang 1\nprogram t\n\nenum Req { A { name: Text } }\n\n"
                "export rule decide(r: Req): Verdict =\n"
                "  match r {\n"
                "    A { name } => if len(name) == 3 then Allow\n"
                '               else Deny { reasons: [Reason { clause: "c", text: "t", evidence: [] }] },\n'
                "  };\n")
        checked, _ = check_text(prog)
        ev = Evaluator(checked)
        self.assertEqual(ev.decide(decode(checked, {"kind": "A", "name": "abc"}))["verdict"], "allow")
        self.assertEqual(ev.decide(decode(checked, {"kind": "A", "name": "abcd"}))["verdict"], "deny")

    def test_all_requires_bool_lambda(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };\n"
            "rule every(xs: List<Int>): Bool = all(xs, |x| x);")
        self.assertIn("E3001", ids_of(text))

    def test_map_returns_list_of_body_type(self):
        text = PROG.replace(
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };",
            "rule mk(a: Text, b: Int): Pair = Pair { a: a, b: b };\n"
            "rule names(xs: List<Text>): List<Int> = map(xs, |x| len([x]));")
        self.assertEqual(ids_of(text), [])

    def test_brand_without_refinement_is_allowed(self):
        # a brand over a bare base carries no refinements; it must not crash the checker
        text = ("lang 1\nprogram t\n"
                "opaque type SeatId = Text;\n"
                "export rule decide(r: SeatId): Verdict = Allow;\n")
        self.assertEqual(ids_of(text), [])

    def test_try_brand_without_refinement_always_succeeds(self):
        text = ("lang 1\nprogram t\n"
                "opaque type SeatId = Text;\n"
                "export rule decide(r: SeatId): Verdict =\n"
                "  match try SeatId(\"anything at all\") {\n"
                "    Some { value: x } => Allow,\n"
                "    None => Deny { reasons: [Reason {\n"
                "      clause: \"never\", text: \"unreachable\", evidence: [],\n"
                "    }] },\n"
                "  };\n")
        self.assertEqual(ids_of(text), [])


class TestNaming(unittest.TestCase):
    def test_lowercase_type_name_is_E2008(self):
        self.assertIn("E2008", ids_of(base(extra="record thing { a: Int }")))

    def test_lowercase_variant_name_is_E2008(self):
        self.assertIn("E2008", ids_of(base(extra="enum Thing { one }")))

    def test_upper_camel_field_is_E2008(self):
        self.assertIn("E2008", ids_of(base(extra="record Thing { BadField: Int }")))

    def test_upper_camel_const_is_E2008(self):
        self.assertIn("E2008", ids_of(base(extra="const Foo: Int = 1;")))

    def test_upper_camel_rule_is_E2008(self):
        self.assertIn("E2008", ids_of(base(extra="rule Make(x: Int): Int = x;")))

    def test_upper_camel_parameter_is_E2008(self):
        self.assertIn("E2008", ids_of(base(extra="rule f(X: Int): Int = X;")))

    def test_upper_camel_let_is_E2008(self):
        self.assertIn("E2008", ids_of(base(body="{ let Foo: Int = 1; Allow }")))

    def test_camel_case_pattern_binding_is_E2008(self):
        text = ("lang 1\nprogram t\n"
                "enum Req { One { n: Int }, Two }\n"
                "export rule decide(r: Req): Verdict =\n"
                "  match r { One { n: badName } => Allow, Two => Allow };\n")
        self.assertIn("E2008", ids_of(text))

    def test_underscore_prefixed_binding_is_allowed(self):
        self.assertEqual(ids_of(base(body="{ let _tmp: Int = 1; Allow }")), [])

    def test_non_ascii_identifier_is_a_lexical_error(self):
        self.assertIn("E1001", ids_of(base(extra="const é: Int = 1;")))

    def test_upper_camel_program_name_is_E2008(self):
        text = ("lang 1\nprogram Bad\n\n"
                "export rule decide(r: Int): Verdict = Allow;\n")
        self.assertIn("E2008", ids_of(text))


if __name__ == "__main__":
    unittest.main()
