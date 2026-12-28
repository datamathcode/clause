#!/usr/bin/env python3
"""Defect-detection benchmark: how much does the checker catch before any test runs?

Inject semantic defects into the reference contract (eval/solution.clause) and into
the Python baseline (eval/solution.py), then ask, per defect:

  clause_compile  does `clause check` reject it before any fixture runs?
  clause_fixture  does the 25-fixture suite catch it?
  py_compile      does Python reject it? (syntax only — there is no type checker)
  py_fixture      does the 25-fixture suite catch it?

A defect that nothing catches is the point: that is the contract silently wrong.

Usage:  python3 eval/defects.py [--json out.json] [--md out.md]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

EVAL = Path(__file__).resolve().parent
ROOT = EVAL.parent
FIXTURES = json.loads((EVAL / "fixtures" / "verdicts.json").read_text(encoding="utf-8"))["fixtures"]

sys.path.insert(0, str(ROOT / "src"))

from clause.check import check_program  # noqa: E402
from clause.decode import decode  # noqa: E402
from clause.diag import DiagError, Source  # noqa: E402
from clause.eval import Evaluator  # noqa: E402
from clause.parser import parse  # noqa: E402

CLAUSE_REF = (EVAL / "solution.clause").read_text(encoding="utf-8")
PY_REF = (EVAL / "solution.py").read_text(encoding="utf-8")

# (id, description, clause old->new, python old->new, expected detection)
DEFECTS = [
    ("D01", "inverted approver check",
     "ap.approver != rc.approver", "ap.approver == rc.approver",
     'approval["approver"] != cls["approver"]', 'approval["approver"] == cls["approver"]',
     "fixtures"),
    ("D02", "self-approval allowed",
     "ap.approver == requested_by", "false",
     'if approval["approver"] == r["requested_by"]:', "if False:",
     "fixtures"),
    ("D03", "approval/action/target match dropped",
     "(ap.action != action) or (ap.target != target)", "false",
     'if approval["action"] != r["action"] or approval["target"] != r["target"]:', "if False:",
     "fixtures"),
    ("D04", "risk gate dropped (everything allowed)",
     "not rc.requires_approval", "true",
     'if not cls["requires_approval"]:', "if True:",
     "fixtures"),
    ("D05", "self-review allowed",
     "author == reviewer", "false",
     'if r["author"] == r["reviewer"]:', "if False:",
     "fixtures"),
    ("D06", "review verdict check dropped",
     'verdict != "approve"', "false",
     'if r["verdict"] != "approve":', "if False:",
     "fixtures"),
    ("D07", "stale-sha check dropped",
     "reviewed_sha != head_sha", "false",
     'if r["reviewed_sha"] != r["head_sha"]:', "if False:",
     "fixtures"),
    ("D08", "checks-green dropped",
     "not checks_green", "false",
     'if not r["checks_green"]:', "if False:",
     "fixtures"),
    ("D09", "protected-path check dropped",
     "any(paths, |p| is_protected(p))", "false",
     "if any(p == root or p.startswith(root) for p in r[\"paths\"] for root in PROTECTED_PATHS):",
     "if False:",
     "fixtures"),
    ("D10", "handoff sender check dropped",
     "not (contains(spec.from, from))", "false",
     'if r["from"] not in spec["from"]:', "if False:",
     "fixtures"),
    ("D11", "handoff receiver check dropped",
     "not (contains(spec.to, to))", "false",
     'if r["to"] not in spec["to"]:', "if False:",
     "fixtures"),
    ("D12", "handoff field check dropped",
     "not (handoff_fields_ok(spec, fields))", "false",
     "if not given.get(name):", "if False:",
     "fixtures"),
    # compile-time defects: clause rejects them with no fixtures at all
    ("C01", "pattern names a field the enum no longer has",
     "Change { requested_by, action, target, rollback, risk_class, approval } =>",
     "Change { requester, action, target, rollback, risk_class, approval } =>",
     None, None, "compile"),
    ("C02", "match arm removed (non-exhaustive)",
     "    Review { author, reviewer, verdict, head_sha, reviewed_sha, checks_green, paths } =>\n"
     "      decide_review(author, reviewer, verdict, head_sha, reviewed_sha, checks_green, paths),\n",
     "",
     None, None, "compile"),
    ("C03", "field type changed under a use",
     "checks_green: Bool,", "checks_green: Int,",
     None, None, "compile"),
    ("C04", "refinement dropped from an opaque type",
     'opaque type SeatId = Text(pat: "^[a-z][a-z0-9-]*$");',
     "opaque type SeatId = Text;",
     None, None, "none"),
]


def clause_check(text: str) -> list[dict]:
    """Compile-only check: diagnostics, or []."""
    try:
        src = Source("mutant.clause", text)
        checked = check_program(src, parse(src))
    except DiagError as exc:
        return [d.to_json() for d in exc.diagnostics]
    return []


def clause_verdict(text: str, request: dict) -> str:
    src = Source("mutant.clause", text)
    checked = check_program(src, parse(src))
    try:
        return Evaluator(checked).decide(decode(checked, request))["verdict"]
    except DiagError as exc:
        return f"error:{exc.diagnostics[0].id}"


def load_python(path: Path):
    spec = importlib.util.spec_from_file_location("mutant_solution", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def python_verdict(text: str, request: dict) -> str:
    """Evaluate a mutated Python baseline against one request."""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as fh:
        fh.write(text)
        path = Path(fh.name)
    try:
        return load_python(path).decide(request)
    except Exception as exc:  # noqa: BLE001
        return f"error:{type(exc).__name__}"
    finally:
        path.unlink()


def run() -> dict:
    rows = []
    for did, desc, c_old, c_new, p_old, p_new, expect in DEFECTS:
        if c_old not in CLAUSE_REF:
            raise SystemExit(f"{did}: clause mutation not found: {c_old[:60]!r}")
        mutant = CLAUSE_REF.replace(c_old, c_new, 1)
        diags = clause_check(mutant)
        compile_caught = bool(diags)
        fixture_caught: list[str] = []
        if not compile_caught:
            for f in FIXTURES:
                try:
                    got = clause_verdict(mutant, f["request"])
                except Exception as exc:  # noqa: BLE001
                    got = f"error:{type(exc).__name__}"
                if got != f["expect"]:
                    fixture_caught.append(f["id"])

        py_row = {"compile": False, "fixture": []}
        if p_old is not None:
            if p_old not in PY_REF:
                raise SystemExit(f"{did}: python mutation not found: {p_old[:60]!r}")
            mutant_py = PY_REF.replace(p_old, p_new, 1)
            for f in FIXTURES:
                try:
                    got = python_verdict(mutant_py, f["request"])
                except Exception as exc:  # noqa: BLE001
                    got = f"error:{type(exc).__name__}"
                if got != f["expect"]:
                    py_row["fixture"].append(f["id"])

        rows.append({
            "id": did,
            "description": desc,
            "expect": expect,
            "clause": {"compile": compile_caught,
                       "compile_ids": sorted({d["id"] for d in diags}),
                       "fixture": fixture_caught},
            "python": py_row,
            "caught_by": sorted(
                (["compile"] if compile_caught else [])
                + (["fixtures"] if fixture_caught else [])
                + (["python-fixtures"] if py_row["fixture"] else [])),
        })

    total = len(rows)
    compile_caught = sum(1 for r in rows if r["clause"]["compile"])
    fixture_caught = sum(1 for r in rows if r["clause"]["fixture"])
    py_fixture_caught = sum(1 for r in rows if r["python"]["fixture"])
    silent = sum(1 for r in rows
                 if not r["clause"]["compile"] and not r["clause"]["fixture"]
                 and not r["python"]["fixture"])
    return {"defects": total,
            "clause_compile_caught": compile_caught,
            "clause_fixture_caught": fixture_caught,
            "python_compile_caught": 0,
            "python_fixture_caught": py_fixture_caught,
            "undetected_by_everything": silent,
            "rows": rows}


def to_md(summary: dict) -> str:
    out = ["# Defect detection", "",
           f"{summary['defects']} injected semantic defects.", ""]
    out.append("| defect | clause compile | clause fixtures | python fixtures | caught by |")
    out.append("|---|---|---|---|---|")
    for r in summary["rows"]:
        out.append(f"| {r['id']} {r['description']} | "
                   f"{'yes' if r['clause']['compile'] else 'no'}"
                   f"{' (' + ', '.join(r['clause']['compile_ids']) + ')' if r['clause']['compile'] else ''} | "
                   f"{len(r['clause']['fixture'])} | {len(r['python']['fixture'])} | "
                   f"{', '.join(r['caught_by']) or 'NOTHING'} |")
    out += ["",
            f"- clause checker rejects **{summary['clause_compile_caught']}/{summary['defects']}** "
            "before any fixture runs",
            f"- the 25-fixture suite catches **{summary['clause_fixture_caught']}/{summary['defects']}** "
            "clause mutants",
            f"- the same suite catches **{summary['python_fixture_caught']}/{summary['defects']}** "
            "python mutants",
            f"- **{summary['undetected_by_everything']}** are caught by nothing: the contract is "
            "silently wrong"]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json")
    ap.add_argument("--md")
    args = ap.parse_args()
    summary = run()
    if args.json:
        Path(args.json).write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    if args.md:
        Path(args.md).write_text(to_md(summary), encoding="utf-8")
    print(f"defects {summary['defects']}: clause compile {summary['clause_compile_caught']}, "
          f"clause fixtures {summary['clause_fixture_caught']}, "
          f"python fixtures {summary['python_fixture_caught']}, "
          f"undetected {summary['undetected_by_everything']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
