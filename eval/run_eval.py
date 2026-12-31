#!/usr/bin/env python3
"""clause eval — how many repair turns does a model need to get a contract right?

Two arms, the same contract, the same 25 fixtures:

  clause   write `contract.clause`; the loop feeds back `clause check` diagnostics (diag/v1)
  python   write `contract.py`;     the loop feeds back the traceback / wrong verdicts

For each model x trial the harness starts the model at the task, takes its file,
runs the checker, and if it is not green, sends the diagnostic (or the failing
fixtures) back as the next user message. It stops at the first turn that passes
every fixture.

Recorded per trial: diagnostics on the first submission, turns to compile, turns
to green, and prompt+completion tokens to green.

Usage:
  python3 eval/run_eval.py --selftest
  python3 eval/run_eval.py --run --arms clause,python \\
      --models deepseek-v4.1-flash:cloud,kimi-k3:cloud \\
      --trials 3 --out eval/results/2026-12-28
  python3 eval/run_eval.py --summarise eval/results/2026-12-28
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

EVAL = Path(__file__).resolve().parent
ROOT = EVAL.parent
FIXTURES = json.loads((EVAL / "fixtures" / "verdicts.json").read_text(encoding="utf-8"))["fixtures"]
TASK = (EVAL / "task.md").read_text(encoding="utf-8")
REFERENCE = (EVAL / "language-reference.md").read_text(encoding="utf-8")
PY = sys.executable
ENV = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
API = os.environ.get("CLAUSE_EVAL_API", "http://192.168.0.185:30068/v1/chat/completions")
VERDICTS = ("allow", "needs_approval", "deny")

BRIEF = ("\n\nAnswer directly: at most two sentences of explanation before the code "
         "block, then the complete program. Do not deliberate at length.\n")

CLAUSE_DELIVERABLE = """
## What to write

Write the whole program in a single file named `contract.clause`.
An automated checker will run

    clause check contract.clause <request.json>

for each of a set of test requests, and compare the `verdict` field of the JSON
printed on stdout with the expected verdict (allow / needs_approval / deny).
Exit codes: 0 allow, 1 needs_approval, 2 deny, 3 compile or decode error.

Reply with the complete program in one ```clause code block and nothing else.
"""

PY_DELIVERABLE = """
## What to write

Write the whole program in a single file named `contract.py`.
An automated checker will run

    python3 contract.py <request.json>

for each of a set of test requests, and compare the single word printed on
stdout with the expected verdict (allow / needs_approval / deny).

Reply with the complete program in one ```python code block and nothing else.
"""

SYSTEM = {
    "clause": ("You are writing a program in clause. The language reference follows.\n\n"
               + REFERENCE + BRIEF),
    "python": "You are writing a small Python program." + BRIEF,
}
DELIVERABLE = {"clause": CLAUSE_DELIVERABLE, "python": PY_DELIVERABLE}
FILENAME = {"clause": "contract.clause", "python": "contract.py"}
FENCE = {"clause": "clause", "python": "python"}


# ---------------------------------------------------------------- model call

def chat(model: str, messages: list[dict], temperature: float, max_tokens: int,
         timeout: int = 300) -> tuple[str, dict]:
    body = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "reasoning_effort": "low",
    }).encode()
    req = urllib.request.Request(API, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read())
    choice = (data.get("choices") or [{}])[0]
    content = choice.get("message", {}).get("content") or ""
    usage = dict(data.get("usage") or {})
    usage["finish_reason"] = choice.get("finish_reason")
    return content, usage


def chat_retry(model: str, messages: list[dict], temperature: float, max_tokens: int,
               attempts: int = 3) -> tuple[str, dict]:
    last = None
    for i in range(attempts):
        try:
            return chat(model, messages, temperature, max_tokens)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError) as exc:
            last = exc
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"model call failed after {attempts} attempts: {last}")


def extract_code(reply: str) -> str | None:
    blocks = re.findall(r"```[a-zA-Z0-9_+.-]*[ \t]*\n(.*?)```", reply, flags=re.S)
    if blocks:
        return max(blocks, key=len).strip("\n") + "\n"
    # A model that writes the program as plain text (often indented, as in its
    # reply) still wrote a program: take it from the `lang` header to the end.
    # Refusing it scores a correct program as a language failure.
    lines = reply.splitlines()
    for start, line in enumerate(lines):
        if re.match(r"^\s*lang\s+\d+\b", line):
            body = [l for l in lines[start:]]
            indent = min((len(l) - len(l.lstrip()) for l in body if l.strip()), default=0)
            return "\n".join(l[indent:] if l.strip() else "" for l in body).strip("\n") + "\n"
    return None


# ---------------------------------------------------------------- grading

def clause_check(path: Path) -> tuple[bool, list[dict]]:
    proc = subprocess.run([PY, "-m", "clause.cli", "check", str(path)],
                          capture_output=True, text=True, env=ENV, timeout=60)
    if proc.returncode == 0:
        return True, []
    try:
        payload = json.loads(proc.stderr)
        diags = payload["diagnostics"]
    except json.JSONDecodeError:
        diags = [{"schema": "diag/v1", "id": "E0000", "severity": "error",
                  "text": (proc.stderr or proc.stdout).strip()[-2000:]}]
    return False, diags


def py_check(path: Path) -> tuple[bool, list[dict]]:
    proc = subprocess.run([PY, "-m", "py_compile", str(path)],
                          capture_output=True, text=True, timeout=60)
    if proc.returncode == 0:
        return True, []
    return False, [{"text": (proc.stderr or proc.stdout).strip()[-2000:]}]


def run_request(arm: str, program: Path, request: dict) -> tuple[str | None, str | None]:
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(request, fh)
        rpath = fh.name
    try:
        if arm == "clause":
            proc = subprocess.run([PY, "-m", "clause.cli", "check", str(program), rpath],
                                  capture_output=True, text=True, env=ENV, timeout=60)
            if proc.returncode == 3:
                return None, (proc.stderr or proc.stdout).strip()[:2000]
            try:
                return json.loads(proc.stdout).get("verdict"), None
            except json.JSONDecodeError:
                return None, f"stdout was not JSON: {proc.stdout[:300]!r}"
        proc = subprocess.run([PY, str(program), rpath], capture_output=True, text=True, timeout=20)
        if proc.returncode != 0:
            return None, (proc.stderr or proc.stdout).strip()[-2000:]
        out = proc.stdout.strip()
        if out not in VERDICTS:
            return None, f"stdout was {out!r}, not one of {VERDICTS}"
        return out, None
    finally:
        os.unlink(rpath)


def grade(arm: str, program: Path) -> tuple[list[dict], list[dict]]:
    failures, errors = [], []
    for f in FIXTURES:
        got, err = run_request(arm, program, f["request"])
        if err is not None:
            errors.append({"id": f["id"], "error": err})
        elif got != f["expect"]:
            failures.append({"id": f["id"], "expect": f["expect"], "got": got})
    return failures, errors


# ---------------------------------------------------------------- feedback text

def compile_feedback(arm: str, diags: list[dict]) -> str:
    if arm == "clause":
        return ("`clause check contract.clause` rejected the program. These are the diagnostics "
                "(diag/v1 JSON):\n\n" + json.dumps(diags, indent=1)
                + "\n\nReply with the complete corrected program in one ```clause code block.")
    text = diags[0]["text"] if diags else ""
    return (f"`python3 -m py_compile contract.py` failed:\n\n{text}\n\n"
            "Reply with the complete corrected program in one ```python code block.")


def verdict_feedback(arm: str, failures: list[dict], errors: list[dict]) -> str:
    fence = FENCE[arm]
    parts = []
    if errors:
        first = errors[0]
        parts.append(f"Running the program on `{first['id']}` failed:\n\n{first['error']}")
    if failures:
        lines = "\n".join(f"  {f['id']}: expected {f['expect']}, got {f['got']}" for f in failures)
        parts.append("The verdict is wrong on "
                     f"{len(failures) + len(errors)} of {len(FIXTURES)} test requests:\n\n{lines}")
    return "\n\n".join(parts) + f"\n\nReply with the complete corrected program in one ```{fence} code block."


# ---------------------------------------------------------------- one trial

def run_trial(arm: str, model: str, trial: int, out_dir: Path, max_turns: int,
              temperature: float, max_tokens: int) -> dict:
    ws = Path(tempfile.mkdtemp(prefix=f"clause-eval-{arm}-"))
    program = ws / FILENAME[arm]
    messages = [
        {"role": "system", "content": SYSTEM[arm]},
        {"role": "user", "content": TASK + DELIVERABLE[arm]},
    ]
    tdir = out_dir / "transcripts" / f"{arm}-{model.replace(':', '_')}-t{trial}"
    tdir.mkdir(parents=True, exist_ok=True)

    rec = {
        "arm": arm, "model": model, "trial": trial,
        "passed": False, "turns": 0,
        "turns_to_compile": None, "turns_to_green": None,
        "diagnostics_initial": None, "tokens_prompt": 0, "tokens_completion": 0,
        "tokens_to_compile": None, "tokens_to_green": None,
        "failure_rounds": 0, "history": [],
    }

    for turn in range(1, max_turns + 1):
        rec["turns"] = turn
        try:
            reply, usage = chat_retry(model, messages, temperature, max_tokens)
        except RuntimeError as exc:
            rec["error"] = str(exc)
            break
        pt, ct = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        rec["tokens_prompt"] += pt
        rec["tokens_completion"] += ct
        total = rec["tokens_prompt"] + rec["tokens_completion"]
        (tdir / f"turn-{turn}.txt").write_text(reply, encoding="utf-8")

        code = extract_code(reply)
        if code is None:
            rec["history"].append({"turn": turn, "prompt_tokens": pt, "completion_tokens": ct,
                                   "outcome": "no-code-block",
                                   "finish_reason": usage.get("finish_reason")})
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content":
                             "No fenced code block was found in your reply. Reply with the "
                             f"complete program in one ```{FENCE[arm]} code block."})
            continue

        program.write_text(code, encoding="utf-8")
        (tdir / "final.txt").write_text(code, encoding="utf-8")

        ok, diags = clause_check(program) if arm == "clause" else py_check(program)
        if not ok:
            if turn == 1:
                rec["diagnostics_initial"] = len(diags)
            rec["history"].append({"turn": turn, "prompt_tokens": pt, "completion_tokens": ct,
                                   "compiles": False, "diagnostics": len(diags)})
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content": compile_feedback(arm, diags)})
            continue

        if rec["turns_to_compile"] is None:
            rec["turns_to_compile"] = turn
            rec["tokens_to_compile"] = total

        failures, errors = grade(arm, program)
        n_bad = len(failures) + len(errors)
        rec["history"].append({"turn": turn, "prompt_tokens": pt, "completion_tokens": ct,
                               "compiles": True, "wrong": n_bad})
        if n_bad == 0:
            rec["passed"] = True
            rec["turns_to_green"] = turn
            rec["tokens_to_green"] = total
            break
        rec["failure_rounds"] += 1
        messages.append({"role": "assistant", "content": reply})
        messages.append({"role": "user", "content": verdict_feedback(arm, failures, errors)})

    return rec


# ---------------------------------------------------------------- summary

def summarise(out_dir: Path) -> dict:
    rows = [json.loads(line) for line in (out_dir / "results.jsonl").read_text().splitlines() if line.strip()]
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        groups.setdefault((r["arm"], r["model"]), []).append(r)

    def median(xs):
        xs = sorted(xs)
        if not xs:
            return None
        n = len(xs)
        return xs[n // 2] if n % 2 else round((xs[n // 2 - 1] + xs[n // 2]) / 2, 1)

    summary = {"trials": len(rows), "groups": []}
    for (arm, model), rs in sorted(groups.items()):
        passed = [r for r in rs if r["passed"]]
        summary["groups"].append({
            "arm": arm, "model": model, "trials": len(rs), "passed": len(passed),
            "pass_rate": round(len(passed) / len(rs), 3),
            "median_turns_to_green": median([r["turns_to_green"] for r in passed]),
            "median_turns_all": median([r["turns_to_green"] or r["turns"] for r in rs]),
            "median_diagnostics_initial": median(
                [r["diagnostics_initial"] for r in rs if r["diagnostics_initial"] is not None]),
            "median_tokens_to_green": median([r["tokens_to_green"] for r in passed]),
            "first_try_passes": sum(1 for r in passed if r["turns_to_green"] == 1),
        })
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    return summary


def print_summary(summary: dict) -> None:
    head = (f"{'arm':<7} {'model':<28} {'n':>2} {'pass':>5} {'turns':>6} "
            f"{'diag0':>5} {'tok':>8} {'1st':>3}")
    print(head)
    print("-" * len(head))
    for g in summary["groups"]:
        print(f"{g['arm']:<7} {g['model']:<28} {g['trials']:>2} {g['pass_rate']:>5} "
              f"{str(g['median_turns_to_green']):>6} {str(g['median_diagnostics_initial']):>5} "
              f"{str(g['median_tokens_to_green']):>8} {g['first_try_passes']:>3}")


# ---------------------------------------------------------------- modes

def selftest() -> int:
    bad = 0
    for arm, path in (("clause", EVAL / "solution.clause"), ("python", EVAL / "solution.py")):
        failures, errors = grade(arm, path)
        ok = not failures and not errors
        print(f"selftest {arm:<7} {path.name:<14} "
              f"{'PASS' if ok else 'FAIL'} ({len(failures)} wrong, {len(errors)} errors)")
        for f in (failures + errors)[:5]:
            print("   ", f)
        bad += 0 if ok else 1
    return 1 if bad else 0


def run(args: argparse.Namespace) -> int:
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    log = (out_dir / "results.jsonl").open("a", encoding="utf-8")
    for arm in arms:
        for model in models:
            for trial in range(1, args.trials + 1):
                t0 = time.time()
                rec = run_trial(arm, model, trial, out_dir, args.max_turns, args.temperature,
                                args.max_tokens)
                rec["seconds"] = round(time.time() - t0, 1)
                log.write(json.dumps(rec) + "\n")
                log.flush()
                print(f"[{arm:<6}] {model:<28} trial {trial}: passed={rec['passed']} "
                      f"turns={rec['turns']} diag0={rec['diagnostics_initial']} "
                      f"tokens={rec['tokens_prompt'] + rec['tokens_completion']} "
                      f"({rec['seconds']}s)")
    log.close()
    summary = summarise(out_dir)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print_summary(summary)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true", help="run both reference solutions against the fixtures")
    ap.add_argument("--run", action="store_true", help="run live trials")
    ap.add_argument("--summarise", metavar="DIR", help="summarise an existing results directory")
    ap.add_argument("--arms", default="clause,python")
    ap.add_argument("--models", default="deepseek-v4.1-flash:cloud")
    ap.add_argument("--trials", type=int, default=3)
    ap.add_argument("--max-turns", type=int, default=6)
    ap.add_argument("--temperature", type=float, default=0.4)
    ap.add_argument("--max-tokens", type=int, default=32000,
                    help="completion budget per turn; 16k truncated long programs mid-write "
                         "(frontier/max32k: minimax empty replies with finish_reason=length)")
    ap.add_argument("--out", default=str(EVAL / "results" / "run"))
    args = ap.parse_args()

    if args.selftest:
        return selftest()
    if args.summarise:
        summary = summarise(Path(args.summarise))
        print_summary(summary)
        return 0
    if args.run:
        return run(args)
    ap.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
