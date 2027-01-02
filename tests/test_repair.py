"""The diff-repair protocol: one attempt, then full rewrites."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))

import repair  # noqa: E402


PROGRAM = "alpha\nbeta\ngamma\ndelta\n"


class TestApply(unittest.TestCase):
    def test_a_single_hunk_replaces_the_right_line(self):
        diff = ("--- a/program.clause\n+++ b/program.clause\n"
                "@@ -2,3 +2,3 @@\n beta\n-gamma\n+Gamma\n delta\n")
        text, err = repair.apply_unified_diff(PROGRAM, diff)
        self.assertEqual(err, "")
        self.assertEqual(text, "alpha\nbeta\nGamma\ndelta\n")

    def test_two_hunks_apply_in_one_pass(self):
        diff = ("--- a/program.clause\n+++ b/program.clause\n"
                "@@ -1,1 +1,1 @@\n-alpha\n+ALPHA\n"
                "@@ -4,1 +4,1 @@\n-delta\n+DELTA\n")
        text, err = repair.apply_unified_diff(PROGRAM, diff)
        self.assertEqual(err, "")
        self.assertEqual(text, "ALPHA\nbeta\ngamma\nDELTA\n")

    def test_missing_context_is_refused_not_fuzzed(self):
        # R3 spirit: a hunk that does not match must be reported, never guessed at
        diff = ("--- a/program.clause\n+++ b/program.clause\n"
                "@@ -2,1 +2,1 @@\n-nosuchline\n+something\n")
        text, err = repair.apply_unified_diff(PROGRAM, diff)
        self.assertIsNone(text)
        self.assertIn("context not found", err)

    def test_a_diff_without_hunks_is_refused(self):
        text, err = repair.apply_unified_diff(PROGRAM, "--- a\n+++ b\n")
        self.assertIsNone(text)
        self.assertIn("no hunks", err)


class TestExtract(unittest.TestCase):
    def test_fenced_diff_is_found(self):
        reply = "here you go\n```diff\n--- a/p\n+++ b/p\n@@ -1 +1 @@\n-a\n+b\n```\n"
        self.assertIn("@@ -1 +1 @@", repair.extract_diff(reply))

    def test_bare_diff_is_found(self):
        reply = "--- a/p\n+++ b/p\n@@ -1 +1 @@\n-a\n+b\n"
        self.assertTrue(repair.extract_diff(reply).startswith("---"))

    def test_a_whole_program_reply_is_not_a_diff(self):
        self.assertIsNone(repair.extract_diff("```clause\nlang 1\nprogram t\n```"))


class TestState(unittest.TestCase):
    def test_one_attempt_then_full_rewrites(self):
        state = repair.RepairState(protocol="diff")
        self.assertEqual(state.mode, "diff")
        self.assertIn("unified diff", state.prompt([{"id": "E1001"}], "rewrite please"))
        # a successful patch still spends the single attempt
        state.consume("```diff\n--- a/p\n+++ b/p\n@@ -2,1 +2,1 @@\n-beta\n+BETA\n```", PROGRAM)
        self.assertEqual(state.mode, "full")
        self.assertEqual(state.prompt([{"id": "E1001"}], "rewrite please"), "rewrite please")

    def test_a_rejected_patch_is_counted_and_spends_the_attempt(self):
        state = repair.RepairState(protocol="diff")
        patched, err = state.consume("no diff here", PROGRAM)
        self.assertIsNone(patched)
        self.assertEqual(state.patch_failures, 1)
        self.assertEqual(state.mode, "full")

    def test_the_full_protocol_never_asks_for_a_diff(self):
        state = repair.RepairState(protocol="full")
        self.assertEqual(state.mode, "full")
        self.assertEqual(state.prompt([{"id": "E1001"}], "rewrite please"), "rewrite please")


if __name__ == "__main__":
    unittest.main()
