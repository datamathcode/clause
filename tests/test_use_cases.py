"""The use cases are executable claims, not prose: every contract must check,
every fixture must reach the verdict its manifest declares, and every manifest
must exercise all three verdicts on the fixtures it ships with.

A use case may ship more than one manifest — `expected.json` for the
demonstration contract and `expected-*.json` for a product shape of the same
policy — so manifests are discovered by name rather than assumed one per folder.
"""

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


def manifests():
    """Yield (label, directory, manifest path) for every expected*.json."""
    for name in sorted(os.listdir(USE_CASES)):
        directory = os.path.join(USE_CASES, name)
        if not os.path.isdir(directory):
            continue
        for entry in sorted(os.listdir(directory)):
            if entry.startswith("expected") and entry.endswith(".json"):
                yield f"{name}/{entry}", directory, os.path.join(directory, entry)


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


class TestUseCases(unittest.TestCase):
    def test_every_contract_checks_clean(self):
        found = list(manifests())
        self.assertGreaterEqual(len(found), 3)
        for label, directory, path in found:
            with self.subTest(manifest=label):
                contract = os.path.join(directory, load(path)["contract"])
                code, out, err = run("check", contract)
                self.assertEqual((code, out, err), (0, "", ""))

    def test_each_fixture_reaches_its_declared_outcome(self):
        for label, directory, path in manifests():
            manifest = load(path)
            contract = os.path.join(directory, manifest["contract"])
            for request, expect in manifest["cases"].items():
                with self.subTest(manifest=label, request=request):
                    code, out, err = run("check", contract, os.path.join(directory, request))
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

    def test_every_manifest_exercises_all_three_verdicts(self):
        for label, directory, path in manifests():
            seen = {c["verdict"] for c in load(path)["cases"].values() if "verdict" in c}
            with self.subTest(manifest=label):
                self.assertEqual(seen, VERDICTS)

    def test_manifests_name_only_shipped_fixtures(self):
        for label, directory, path in manifests():
            manifest = load(path)
            self.assertTrue(os.path.isfile(os.path.join(directory, manifest["contract"])))
            for request in manifest["cases"]:
                with self.subTest(manifest=label, request=request):
                    self.assertTrue(os.path.isfile(os.path.join(directory, request)))


if __name__ == "__main__":
    unittest.main()
