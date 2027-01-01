import os
import subprocess
import sys
import unittest
from pathlib import Path

from support import ROOT


class TestDocs(unittest.TestCase):
    def test_committed_docs_match_the_build(self):
        path = os.path.join(ROOT, "scripts", "build_docs.py")
        proc = subprocess.run([sys.executable, path, "--check"],
                              cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)

    def test_docs_code_blocks_are_highlighted(self):
        page = Path(ROOT) / "site" / "docs" / "language" / "index.html"
        html = page.read_text(encoding="utf-8")
        self.assertIn('class="tok-k"', html)
        self.assertIn('class="tok-t"', html)
        self.assertIn('class="tok-s"', html)


if __name__ == "__main__":
    unittest.main()
