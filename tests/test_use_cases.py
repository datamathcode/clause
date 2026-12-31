"""The use cases are executable claims, not prose: every contract must check,
every fixture must reach the verdict its manifest declares, and every contract
must exercise all three verdicts on the fixtures it ships with."""

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

from support import ROOT

sys.path.insert(0, os.path.join(ROOT, "src"))

from clause.cli import main  # noqa: E402

USE_CASES = os.path.join(ROOT, "use-cases")
VERDICTS = {"allow", "needs_approval", "deny"}


def run(*argv):
    out, err = (io.StringIO() for _ in range(2))
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def case_dirs():
    for name in sorted(os.listdir(USE_CASES)):
        if os.path.isfile(os.path.join(USE_CASES, name, "expected.json")):
            yield name, os.path.join(USE_CASES, name)


class TestUseCases(unittest.TestCase):
    def test_every_contract_checks_clean(self):
        found = list(case_dirs())
        self.assertGreaterEqual(len(found), 3)
        for name, path in found:
            with self.subTest(use_case=name):
                code, out, err = run("check", os.path.join(path, "contract.clause"))
                self.assertEqual((code, out, err), (0, "", ""))

    def test_each_fixture_reaches_its_declared_outcome(self):
        for name, path in case_dirs():
            with open(os.path.join(path, "expected.json"), encoding="utf-8") as fh:
                manifest = json.load(fh)
            contract = os.path.join(path, manifest["contract"])
            for request, expect in manifest["cases"].items():
                with self.subTest(use_case=name, request=request):
                    code, out, err = run("check", contract, os.path.join(path, request))
                    self.assertEqual(code, expect["exit"])
                    if "diag" in expect:
                        ids = [d["id"] for d in json.loads(err)["diagnostics"]]
                        self.assertIn(expect["diag"], ids)
                        continue
                    body = json.loads(out)
                    self.assertEqual(body["verdict"], expect["verdict"])
                    self.assertEqual(sorted(body["proof"]),
                                     ["checker", "contract", "contract_sha256", "lang",
                                      "request_sha256"])
                    if "clause" in expect:
                        self.assertEqual(body["reasons"][0]["clause"], expect["clause"])
                        self.assertTrue(body["reasons"][0]["evidence"])

    def test_every_contract_exercises_all_three_verdicts(self):
        for name, path in case_dirs():
            with open(os.path.join(path, "expected.json"), encoding="utf-8") as fh:
                manifest = json.load(fh)
            seen = {c["verdict"] for c in manifest["cases"].values() if "verdict" in c}
            with self.subTest(use_case=name):
                self.assertEqual(seen, VERDICTS)

    def test_manifests_name_only_shipped_fixtures(self):
        for name, path in case_dirs():
            with open(os.path.join(path, "expected.json"), encoding="utf-8") as fh:
                manifest = json.load(fh)
            self.assertTrue(os.path.isfile(os.path.join(path, manifest["contract"])))
            for request in manifest["cases"]:
                with self.subTest(use_case=name, request=request):
                    self.assertTrue(os.path.isfile(os.path.join(path, request)))


if __name__ == "__main__":
    unittest.main()
