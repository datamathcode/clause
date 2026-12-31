import os
import subprocess
import sys
import unittest

from support import ROOT


class TestDocs(unittest.TestCase):
    def test_committed_docs_match_the_build(self):
        path = os.path.join(ROOT, "scripts", "build_docs.py")
        proc = subprocess.run([sys.executable, path, "--check"],
                              cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)


if __name__ == "__main__":
    unittest.main()
