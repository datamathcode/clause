import os
import re
import unittest

from support import ROOT, check_text


class TestReadme(unittest.TestCase):
    """The program in the README must compile. Documentation drift is a test failure."""

    def test_readme_program_checks(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
            text = fh.read()
        blocks = re.findall(r"```[^\n]*\n(.*?)```", text, flags=re.S)
        programs = [b for b in blocks if b.startswith("lang 1")]
        self.assertTrue(programs, "README has no `lang 1` program block")
        for block in programs:
            check_text(block, path="README.md")


if __name__ == "__main__":
    unittest.main()
