"""eval/language-reference.md is the clause arm's prompt; it must not drift from the checker."""

import unittest
from pathlib import Path

from support import ROOT

from clause.reference import reference

REF = Path(ROOT) / "eval" / "language-reference.md"


class TestEvalLanguageReference(unittest.TestCase):
    def setUp(self):
        self.text = REF.read_text(encoding="utf-8")
        self.payload = reference()

    def test_header_names_the_current_lang(self):
        self.assertIn(f"`lang {self.payload['lang']}`", self.text.splitlines()[0])

    def test_documents_every_language_version(self):
        for lang in self.payload["langs"]:
            self.assertIn(f"lang {lang}", self.text)

    def test_documents_every_effect_with_its_row_syntax(self):
        for effect in self.payload["effects"]:
            self.assertIn(f"[{effect}]", self.text)

    def test_documents_every_refinement_and_builtin(self):
        for refinement in self.payload["refinements"]:
            self.assertIn(refinement, self.text)
        for builtin in self.payload["builtins"]:
            self.assertIn(builtin["name"], self.text)

    def test_documents_decoding_reserved_names_and_identifiers(self):
        self.assertIn("Decoding the request", self.text)
        self.assertIn("`kind`", self.text)
        self.assertIn("reserved", self.text.lower())
        self.assertIn("hyphen", self.text.lower())


if __name__ == "__main__":
    unittest.main()
