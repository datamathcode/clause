#!/usr/bin/env python3
"""Evidence under perturbation: does a proven verdict survive an edit to its contract?

This is the instrument for gap G4 in
`research/agentic-programming-languages/GAPS.md`: nothing in the agentic-language
class measures whether an agent that edits a contract keeps previously proven
verdicts.

Two edit families are applied to the reference contract (`eval/solution.clause`),
which is first proven against all 25 fixtures:

  neutral     a comment, extra whitespace, and a declaration reorder. The semantic
              diff must report no change and none of the 25 proven verdicts may move.
  meaningful  a rule dropped, a comparison flipped, a gate removed, a refinement
              dropped. The semantic diff must report the change, and the verdicts
              that depend on it must move.

Per edit the harness records three independent signals:

  hash_moved        the canonical-form content hash changed. This is the value the
                    `verdict/v1` proof block pins as `contract_sha256`, so it is how
                    a later reader detects that the contract the verdict names is
                    not the contract in front of them.
  semantic_diff     `clause diff` reports an added / removed / changed declaration.
  verdicts_changed  which of the 25 previously proven verdicts moved. A meaningful
                    edit that moves no verdict is *silently invalidating*: a test
                    suite cannot see it, so the hash and the diff are the only
                    detectors.

The Python baseline gets the same edits where a mechanical equivalent exists. It
has no content hash and no semantic diff, so `python_changes` is the only signal it
has — which is the point of the comparison.

Usage:  python3 eval/perturb.py [--json out.json] [--md out.md]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

EVAL = Path(__file__).resolve().parent
ROOT = EVAL.parent

sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(EVAL))

from clause.diag import Source  # noqa: E402
from clause.parser import parse  # noqa: E402
from clause.printer import print_decl, print_program  # noqa: E402

from defects import (  # noqa: E402  (same directory; loads the shared fixtures)
    CLAUSE_REF,
    FIXTURES,
    PY_REF,
    clause_check,
    clause_verdict,
    python_verdict,
)

# (id, description, clause old, clause new)
NEUTRAL_EDITS = [
    ("N01", "comment-only edit",
     "// HAS-SOP-001 as a decision procedure: the reference solution for eval/.\n",
     "// HAS-SOP-001 as a decision procedure: the reference solution for eval/.\n"
     "// Perturbation: this comment changes nothing the checker sees.\n"),
    ("N02", "whitespace-only edit",
     "record RiskClass {\n  id: RiskId,\n",
     "record   RiskClass {\n\n\n  id: RiskId,\n"),
    ("N03", "declaration reorder (two independent opaque types swapped)",
     'opaque type SeatId = Text(pat: "^[a-z][a-z0-9-]*$");\n'
     'opaque type HandoffId = Text(pat: "^H[0-9]+$");',
     'opaque type HandoffId = Text(pat: "^H[0-9]+$");\n'
     'opaque type SeatId = Text(pat: "^[a-z][a-z0-9-]*$");'),
]

# (id, description, clause old, clause new, python old, python new)
MEANINGFUL_EDITS = [
    ("M01", "inverted approver check",
     "ap.approver != rc.approver", "ap.approver == rc.approver",
     'approval["approver"] != cls["approver"]', 'approval["approver"] == cls["approver"]'),
    ("M02", "self-approval gate dropped",
     "ap.approver == requested_by", "false",
     'if approval["approver"] == r["requested_by"]:', "if False:"),
    ("M03", "risk gate dropped (everything allowed)",
     "not rc.requires_approval", "true",
     'if not cls["requires_approval"]:', "if True:"),
    ("M04", "protected-path check dropped",
     "any(paths, |p| is_protected(p))", "false",
     "if any(p == root or p.startswith(root) for p in r[\"paths\"] for root in PROTECTED_PATHS):",
     "if False:"),
    ("M05", "refinement dropped from a brand",
     'opaque type SeatId = Text(pat: "^[a-z][a-z0-9-]*$");',
     "opaque type SeatId = Text;",
     None, None),
    ("M06", "review-verdict check dropped",
     'verdict != "approve"', "false",
     'if r["verdict"] != "approve":', "if False:"),
]


def canonical(text: str) -> str:
    return print_program(parse(Source("mutant.clause", text)))


def contract_hash(text: str) -> str:
    return hashlib.sha256(canonical(text).encode("utf-8")).hexdigest()


def declarations(text: str) -> dict[str, list[str]]:
    program = parse(Source("mutant.clause", text))
    return {d.name: print_decl(d, 0) for d in program.decls}


def semantic_diff(before: str, after: str) -> dict[str, list[str]]:
    a, b = declarations(before), declarations(after)
    common = set(a) & set(b)
    return {
        "added": sorted(set(b) - set(a)),
        "removed": sorted(set(a) - set(b)),
        "changed": sorted(n for n in common if a[n] != b[n]),
    }


def verdicts(text: str) -> dict[str, str]:
    return {f["id"]: clause_verdict(text, f["request"]) for f in FIXTURES}


def python_verdicts(text: str) -> dict[str, str]:
    return {f["id"]: python_verdict(text, f["request"]) for f in FIXTURES}


def _mutate(source: str, old: str, new: str, edit_id: str) -> str:
    if old not in source:
        raise SystemExit(f"{edit_id}: mutation target not found: {old[:60]!r}")
    return source.replace(old, new, 1)


def run() -> dict:
    base_verdicts = verdicts(CLAUSE_REF)
    wrong = [fid for fid, got in base_verdicts.items()
             if got != next(f["expect"] for f in FIXTURES if f["id"] == fid)]
    if wrong:
        raise SystemExit(f"reference contract is not proven on this fixture set: {wrong}")
    base_hash = contract_hash(CLAUSE_REF)
    base_python = python_verdicts(PY_REF)

    rows = []
    edits = ([(e[0], e[1], e[2], e[3], None, None) for e in NEUTRAL_EDITS]
             + [(e[0], e[1], e[2], e[3], e[4], e[5]) for e in MEANINGFUL_EDITS])
    for edit in edits:
        eid, desc, old, new, py_old, py_new = edit
        kind = "neutral" if eid.startswith("N") else "meaningful"
        mutant = _mutate(CLAUSE_REF, old, new, eid)
        diags = clause_check(mutant)
        row = {
            "id": eid, "kind": kind, "description": desc,
            "compiles": not diags,
            "compile_ids": sorted({d["id"] for d in diags}),
            "hash_moved": None, "semantic_diff": None,
            "verdicts_changed": [], "python_changes": None,
        }
        if not diags:
            row["hash_moved"] = contract_hash(mutant) != base_hash
            diff = semantic_diff(CLAUSE_REF, mutant)
            row["semantic_diff"] = diff
            after = verdicts(mutant)
            row["verdicts_changed"] = sorted(
                fid for fid, got in after.items() if got != base_verdicts[fid])
        if py_old is not None:
            py_mutant = _mutate(PY_REF, py_old, py_new, eid + "-py")
            after_py = python_verdicts(py_mutant)
            row["python_changes"] = sorted(
                fid for fid, got in after_py.items() if got != base_python[fid])
        rows.append(row)

    def _differs(row) -> bool:
        d = row["semantic_diff"] or {}
        return bool(d.get("added") or d.get("removed") or d.get("changed"))

    neutral = [r for r in rows if r["kind"] == "neutral"]
    meaningful = [r for r in rows if r["kind"] == "meaningful"]

    summary = {
        "fixtures": len(FIXTURES),
        "contract_sha256": base_hash,
        "neutral_edits": len(neutral),
        "neutral_false_semantic_alarms": sum(1 for r in neutral if _differs(r)),
        "neutral_verdict_changes": sum(len(r["verdicts_changed"]) for r in neutral),
        "neutral_hash_moves": sum(1 for r in neutral if r["hash_moved"]),
        "meaningful_edits": len(meaningful),
        "meaningful_compiled": sum(1 for r in meaningful if r["compiles"]),
        "meaningful_diffed": sum(1 for r in meaningful if _differs(r)),
        "meaningful_missed_by_diff": [r["id"] for r in meaningful if not _differs(r)],
        "silent_invalidations": [r["id"] for r in meaningful if r["compiles"]
                                 and not r["verdicts_changed"]],
        "python_silent_invalidations": [
            r["id"] for r in meaningful
            if r["python_changes"] is not None and not r["python_changes"]],
        "verdict_changes_per_edit": {r["id"]: len(r["verdicts_changed"]) for r in rows},
        "rows": rows,
    }
    return summary


def to_md(s: dict) -> str:
    out = ["# Evidence under perturbation", "",
           f"{s['fixtures']} proven fixture verdicts, "
           f"contract_sha256 `{s['contract_sha256'][:16]}…`.", "",
           "| edit | kind | compiles | hash moved | semantic diff | verdicts changed | python changed |",
           "|---|---|---|---|---|---|---|"]
    for r in s["rows"]:
        d = r["semantic_diff"] or {}
        diff = ", ".join(
            k for k, v in (("added", d.get("added")), ("removed", d.get("removed")),
                           ("changed", d.get("changed"))) if v) or "no"
        py = "—" if r["python_changes"] is None else str(len(r["python_changes"]))
        out.append(f"| {r['id']} {r['description']} | {r['kind']} | "
                   f"{'yes' if r['compiles'] else 'no (' + ', '.join(r['compile_ids']) + ')'} | "
                   f"{'yes' if r['hash_moved'] else 'no'} | {diff} | "
                   f"{len(r['verdicts_changed'])} | {py} |")
    out += [
        "",
        f"- neutral edits: **{s['neutral_false_semantic_alarms']}/{s['neutral_edits']}** "
        f"produced a false semantic alarm; **{s['neutral_verdict_changes']}** previously "
        "proven verdicts moved",
        f"- meaningful edits: **{s['meaningful_diffed']}/{s['meaningful_edits']}** reported by "
        f"the semantic diff, **{len(s['silent_invalidations'])}** silently invalidating "
        f"(no fixture verdict moved): {', '.join(s['silent_invalidations']) or 'none'}",
        f"- python baseline: **{len(s['python_silent_invalidations'])}** of its edits moved no "
        f"verdict and it has no hash or diff to fall back on: "
        f"{', '.join(s['python_silent_invalidations']) or 'none'}",
    ]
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
    print(f"perturbation: {summary['neutral_edits']} neutral "
          f"({summary['neutral_false_semantic_alarms']} false alarms, "
          f"{summary['neutral_verdict_changes']} verdict moves), "
          f"{summary['meaningful_edits']} meaningful "
          f"({summary['meaningful_diffed']} diffed, "
          f"{len(summary['silent_invalidations'])} silent), "
          f"python silent {len(summary['python_silent_invalidations'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
