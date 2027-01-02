#!/usr/bin/env python3
"""Lines or concepts? Same task, same rules, one arm asked to write it terser.

The length work could not separate two explanations: fewer *lines* to emit, or fewer
*concepts* to hold. The 86-line handoff task (69%) and its 126-line verbose twin (46%)
differ in required payload, and the 86 vs 199 comparison also differs in how many request
kinds are covered. Both vary concepts and lines together.

This holds the concepts fixed — identical task, identical fixtures, identical rules — and
varies only the style the spec demands:

  as-is : the task exactly as it ships
  terse : the same task, plus an instruction to write it in <= 55 lines with one-line
          record declarations, no comments, and one short sentence per denial reason

If terseness lifts first-try success, line volume is the causal variable and a compression
feature would pay for itself. If it is flat or worse, the cost is conceptual and no amount
of surface compression will move it — and brevity instructions that induce rule omission
will actively hurt.

    python3 eval/terse_test.py deepseek-v4.1-flash:cloud 20
"""

import json
import re
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT / "src"))
import run_eval as base  # noqa: E402

TASK = ROOT / "eval/tasks/has-sop-001-handoff"
SPEC = (TASK / "task.md").read_text(encoding="utf-8")
FIXTURES = json.loads((TASK / "fixtures.json").read_text())["fixtures"]
OUT = ROOT / "eval/results/experiments/terse-2027-01-02"

TERSE = """

## Style

Write the program compactly, in **55 lines or fewer**:

- declare each record on a single line;
- no comments and no blank-line padding;
- one short sentence per denial reason, and no evidence lists;
- combine conditions into one rule where they ask the same question.

Correctness comes first: every rule the contract needs must still be there. Do not drop a
check to save a line.
"""


def grade(code: str) -> tuple[bool, str]:
    good = 0
    with tempfile.TemporaryDirectory(prefix="terse-") as tmp:
        ws = Path(tmp)
        contract = ws / "c.clause"
        contract.write_text(code, encoding="utf-8")
        for f in FIXTURES:
            rp = ws / "r.json"
            rp.write_text(json.dumps(f["request"]), encoding="utf-8")
            out = subprocess.run(
                [sys.executable, "-m", "clause.cli", "check", str(contract), str(rp)],
                capture_output=True, text=True,
                env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"})
            try:
                verdict = json.loads(out.stdout).get("verdict") if out.stdout.strip() else None
            except json.JSONDecodeError:
                verdict = None
            good += verdict == f["expect"]
    return good == len(FIXTURES), f"{good}/{len(FIXTURES)}"


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    model = sys.argv[1]
    trials = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    (OUT / "replies").mkdir(parents=True, exist_ok=True)
    rows = []
    for arm, prompt in (("as-is", SPEC), ("terse", SPEC + TERSE)):
        for trial in range(1, trials + 1):
            t0 = time.time()
            reply, usage = base.chat_retry(
                model, [{"role": "system", "content": base.SYSTEM["clause"]},
                        {"role": "user", "content": prompt}], 0.2, 32000)
            code = base.extract_code(reply) or ""
            (OUT / "replies" / f"{arm}-{model.replace(':','_')}-t{trial}.txt").write_text(
                reply, encoding="utf-8")
            passed, detail = grade(code) if code.strip() else (False, f"0/{len(FIXTURES)}")
            rec = {"model": model, "arm": arm, "trial": trial, "passed": passed,
                   "detail": detail, "lines": len(code.splitlines()),
                   "tokens": usage.get("completion_tokens", 0) if isinstance(usage, dict) else 0,
                   "seconds": round(time.time() - t0, 1)}
            rows.append(rec)
            (OUT / f"{model.replace(':','_')}.jsonl").write_text(
                "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            print(f"{arm:6s} t{trial:2d}: {detail:4s} lines={rec['lines']:3d} "
                  f"{rec['tokens']:6d}tok {rec['seconds']:5.1f}s", flush=True)
    for arm in ("as-is", "terse"):
        sub = [r for r in rows if r["arm"] == arm]
        k = sum(r["passed"] for r in sub)
        print(f"\n{model} {arm:6s}: {k}/{len(sub)} first-try, "
              f"median {statistics.median(r['lines'] for r in sub):.0f} lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
