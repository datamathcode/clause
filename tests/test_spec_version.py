"""The design spec carries its own semantic version, matching its changelog."""

import re
import unittest
from pathlib import Path

from support import ROOT

SPEC = Path(ROOT) / "docs" / "superpowers" / "specs" / "2026-12-28-clause-design.md"
CHANGELOG = Path(ROOT) / "docs" / "superpowers" / "specs" / "CHANGELOG.md"


def spec_version() -> str | None:
    for line in SPEC.read_text(encoding="utf-8").splitlines()[:20]:
        if line.startswith("Version:"):
            return line.split(":", 1)[1].strip()
    return None


class TestSpecVersion(unittest.TestCase):
    def test_spec_header_has_a_semver_version(self):
        version = spec_version()
        self.assertIsNotNone(version)
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")

    def test_changelog_top_entry_matches_the_spec_header(self):
        match = re.search(r"^## \[(\d+\.\d+\.\d+)\]", CHANGELOG.read_text(encoding="utf-8"), re.M)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), spec_version())


if __name__ == "__main__":
    unittest.main()
