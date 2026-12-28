#!/usr/bin/env python3
"""Render eval/results/<run>/summary.md from results.jsonl."""

from __future__ import annotations

import json
import sys
from pathlib import Path

RUN = Path(sys.argv[1]).resolve()
rows = [json.loads(line) for line in (RUN / "results.jsonl").read_text().splitlines() if line.strip()]

ARMS = ["clause", "python"]
models = sorted({r["model"] for r in rows})


def med(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    return xs[len(xs) // 2] if len(xs) % 2 else round((xs[len(xs) // 2 - 1] + xs[len(xs) // 2]) / 2, 1)


def cell(arm, model):
    rs = [r for r in rows if r["arm"] == arm and r["model"] == model]
    passed = [r for r in rs if r["passed"]]
    turns = [r["turns_to_green"] for r in passed]
    diags = [r["diagnostics_initial"] for r in rs if r["diagnostics_initial"] is not None]
    toks = [r["tokens_to_green"] for r in passed]
    return {
        "n": len(rs),
        "passed": len(passed),
        "turns": med(turns) if turns else None,
        "diags": max(diags) if diags else None,
        "tokens": med(toks) if toks else None,
        "first": sum(1 for r in passed if r["turns_to_green"] == 1),
        "all_tokens": sum(r["tokens_to_green"] or (r["tokens_prompt"] + r["tokens_completion"]) for r in rs),
    }


lines = ["# Results", ""]
lines.append("| arm | model | trials | passed | median turns to green | worst first-submission diagnostics | median tokens to green | first-try passes |")
lines.append("|---|---|---|---|---|---|---|---|")
for arm in ARMS:
    for m in models:
        c = cell(arm, m)
        lines.append(f"| {arm} | `{m}` | {c['n']} | {c['passed']}/{c['n']} | "
                     f"{c['turns'] if c['turns'] is not None else '—'} | "
                     f"{c['diags'] if c['diags'] is not None else '—'} | "
                     f"{c['tokens'] if c['tokens'] is not None else '—'} | {c['first']} |")

lines.append("")
for arm in ARMS:
    rs = [r for r in rows if r["arm"] == arm]
    ok = [r for r in rs if r["passed"]]
    lines.append(f"- **{arm}**: {len(ok)}/{len(rs)} trials green; "
                 f"turns to green {[r['turns_to_green'] for r in ok]}; "
                 f"tokens {sum(cell(arm, m)['all_tokens'] for m in models):,} total")
(RUN / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
