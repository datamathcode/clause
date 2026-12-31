"""Packaging: the PyPI metadata and the publish workflow stay in step with the code."""

import re
import tomllib
import unittest
from pathlib import Path

from support import ROOT

from clause import __version__


class TestPackaging(unittest.TestCase):
    def setUp(self):
        self.root = Path(ROOT)
        self.pyproject = tomllib.loads((self.root / "pyproject.toml").read_text(encoding="utf-8"))

    def test_version_matches_the_package(self):
        self.assertEqual(self.pyproject["project"]["version"], __version__)

    def test_distribution_name_and_console_scripts(self):
        project = self.pyproject["project"]
        self.assertEqual(project["name"], "clause-lang")
        self.assertEqual(project["scripts"], {"clause": "clause.cli:main",
                                               "clause-mcp": "clause.mcp:main"})

    def test_publish_workflow_uses_trusted_publishing(self):
        text = (self.root / ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
        self.assertIn("id-token: write", text)
        self.assertRegex(text, r"pypa/gh-action-pypi-publish@[0-9a-f]{40}(?![0-9a-f])")
        self.assertIn('"v*.*.*"', text)

    def test_readme_links_and_images_are_absolute(self):
        # PyPI renders the README on its own domain: relative links would 404 there
        text = (self.root / "README.md").read_text(encoding="utf-8")
        refs = re.findall(r"\]\(([^)]+)\)", text) + re.findall(r'(?:src|srcset)="([^"]+)"', text)
        for ref in refs:
            self.assertTrue(ref.startswith(("http://", "https://", "#")), ref)


if __name__ == "__main__":
    unittest.main()
