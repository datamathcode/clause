#!/usr/bin/env python3
"""clause suite — a multi-task benchmark over eval/tasks/<id>/.

Each task is a directory holding task.md, fixtures.json, solution.clause and
solution.py; eval/tasks/manifest.json declares the tier of each task.

Grading is the run_eval.py protocol: a trial writes contract.clause (or
contract.py), the checker runs, and if it is not green the diagnostic is fed
back; a trial is green when every fixture verdict matches. pass@1 is the
first-try pass rate — a trial that needed repair turns is solved but not pass@1.

Usage:
  python3 eval/suite.py --selftest
  python3 eval/suite.py --run --models deepseek-v4.1-flash:cloud --trials 1 \\
      --out eval/results/suite-2026-12-28
  python3 eval/suite.py --summarise eval/results/suite-2026-12-28
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path

EVAL = Path(__file__).resolve().parent
ROOT = EVAL.parent
TASKS = EVAL / "tasks"
MANIFEST = TASKS / "manifest.json"
sys.path.insert(0, str(EVAL))

import run_eval as base  # noqa: E402
import repair  # noqa: E402

TIERS = ("smoke", "core", "stretch", "frontier")
EXPECTED_VERDICTS = ("allow", "needs_approval", "deny")


# ---------------------------------------------------------------- loading

def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def tasks() -> list[dict]:
    out = []
    for entry in load_manifest()["tasks"]:
        d = TASKS / entry["id"]
        out.append({
            "id": entry["id"],
            "tier": entry["tier"],
            "title": entry.get("title", entry["id"]),
            "task_md": (d / "task.md").read_text(encoding="utf-8"),
            "fixtures": json.loads((d / "fixtures.json").read_text(encoding="utf-8"))["fixtures"],
            "solution": {"clause": d / "solution.clause", "python": d / "solution.py"},
            "dir": d,
        })
    return out


def validate() -> list[str]:
    """Structural checks on the suite; returns a list of problems (empty = ok)."""
    problems: list[str] = []
    doc = load_manifest()
    entries = doc.get("tasks", [])
    ids = [e["id"] for e in entries]
    if len(ids) != len(set(ids)):
        problems.append("duplicate task id in manifest")
    dirs = sorted(p.name for p in TASKS.iterdir() if p.is_dir())
    if set(dirs) != set(ids):
        problems.append(f"manifest ids {sorted(ids)} != task dirs {dirs}")
    tiers = {e.get("tier") for e in entries}
    for tier in TIERS:
        if tier not in tiers:
            problems.append(f"no task in tier {tier!r}")
    for entry in entries:
        tid = entry["id"]
        d = TASKS / tid
        if entry.get("tier") not in TIERS:
            problems.append(f"{tid}: unknown tier {entry.get('tier')!r}")
        for name in ("task.md", "fixtures.json", "solution.clause", "solution.py"):
            if not (d / name).is_file():
                problems.append(f"{tid}: missing {name}")
        md_path = d / "task.md"
        if md_path.is_file():
            md = md_path.read_text(encoding="utf-8")
            # Self-contained means the spec identifies the request: either by naming the
            # type, or by stating the `kind` that discriminates it. Requiring the former
            # would forbid a neutralised spec from testing whether the type-shape hint
            # was doing the work.
            if ("record Request" not in md and "enum Request" not in md
                    and '"kind"' not in md):
                problems.append(f"{tid}: task.md does not state the request shape")
            ident = tid.replace("-", "_")
            if f"`{ident}`" not in md:
                problems.append(f"{tid}: task.md does not name the program `{ident}`")
        if not (d / "fixtures.json").is_file():
            continue
        fixtures = json.loads((d / "fixtures.json").read_text(encoding="utf-8")).get("fixtures", [])
        if not fixtures:
            problems.append(f"{tid}: no fixtures")
        fids = [f.get("id") for f in fixtures]
        if len(fids) != len(set(fids)):
            problems.append(f"{tid}: duplicate fixture id")
        for f in fixtures:
            if f.get("expect") not in EXPECTED_VERDICTS:
                problems.append(f"{tid}: fixture {f.get('id')} has expect {f.get('expect')!r}")
            if "request" not in f:
                problems.append(f"{tid}: fixture {f.get('id')} has no request")
    return problems


# ---------------------------------------------------------------- grading

def grade(arm: str, program: Path, fixtures: list[dict]) -> tuple[list[dict], list[dict]]:
    failures, errors = [], []
    for f in fixtures:
        got, err = base.run_request(arm, program, f["request"])
        if err is not None:
            errors.append({"id": f["id"], "error": err})
        elif got != f["expect"]:
            failures.append({"id": f["id"], "expect": f["expect"], "got": got})
    return failures, errors


def selftest() -> int:
    problems = validate()
    for p in problems:
        print("problem:", p)
    bad = bool(problems)
    print(f"{'tier':<9} {'task':<20} {'fixtures':>8}  clause        python")
    for t in tasks():
        cells = []
        for arm in ("clause", "python"):
            failures, errors = grade(arm, t["solution"][arm], t["fixtures"])
            ok = not failures and not errors
            bad |= not ok
            cells.append("ok" if ok else f"FAIL ({len(failures)} wrong, {len(errors)} err)")
            for f in (failures + errors)[:3]:
                print("   ", f)
        print(f"{t['tier']:<9} {t['id']:<20} {len(t['fixtures']):>8}  "
              f"{cells[0]:<14} {cells[1]}")
    return 1 if bad else 0


# ---------------------------------------------------------------- one trial

def run_trial(task: dict, arm: str, model: str, trial: int, out_dir: Path,
              max_turns: int, temperature: float, max_tokens: int,
              repair_protocol: str = "diff") -> dict:
    ws = Path(tempfile.mkdtemp(prefix=f"clause-suite-{arm}-"))
    program = ws / base.FILENAME[arm]
    protocol = repair_protocol if arm == "clause" else "full"
    state = repair.RepairState(protocol=protocol, filename=base.FILENAME[arm])
    code = None
    pending_diff = False
    messages = [
        {"role": "system", "content": base.SYSTEM[arm]},
        {"role": "user", "content": task["task_md"] + base.DELIVERABLE[arm]},
    ]
    tdir = out_dir / "transcripts" / task["id"] / f"{arm}-{model.replace(':', '_')}-t{trial}"
    tdir.mkdir(parents=True, exist_ok=True)

    rec = {
        "task": task["id"], "tier": task["tier"], "arm": arm, "model": model, "trial": trial,
        "passed": False, "turns": 0, "turns_to_compile": None, "turns_to_green": None,
        "diagnostics_initial": None, "tokens_prompt": 0, "tokens_completion": 0,
        "tokens_to_compile": None, "tokens_to_green": None, "failure_rounds": 0,
        "empty_replies": 0, "history": [], "repair": {},
    }

    for turn in range(1, max_turns + 1):
        rec["turns"] = turn
        try:
            reply, usage = base.chat_retry(model, messages, temperature, max_tokens)
        except RuntimeError as exc:
            rec["error"] = str(exc)
            break
        pt, ct = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        rec["tokens_prompt"] += pt
        rec["tokens_completion"] += ct
        total = rec["tokens_prompt"] + rec["tokens_completion"]
        (tdir / f"turn-{turn}.txt").write_text(reply, encoding="utf-8")

        if not reply.strip():
            # An empty response is a model/transport outcome, not a language
            # outcome: count it separately so it cannot hide inside pass@1.
            rec["empty_replies"] += 1
            rec["history"].append({"turn": turn, "prompt_tokens": pt,
                                   "completion_tokens": ct, "outcome": "empty-response",
                                   "finish_reason": usage.get("finish_reason")})
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content":
                             "Your reply was empty. Reply with the complete program in one "
                             f"```{base.FENCE[arm]} code block."})
            continue

        if pending_diff and code is not None:
            patched, err = state.consume(reply, code)
            pending_diff = False
            if patched is None:
                rec["history"].append({"turn": turn, "prompt_tokens": pt, "completion_tokens": ct,
                                        "outcome": "patch-rejected", "error": err[:160]})
                messages.append({"role": "assistant", "content": reply})
                messages.append({"role": "user", "content":
                                 f"That diff did not apply: {err}. "
                                 f"Reply with the whole corrected program in one "
                                 f"```{base.FENCE[arm]} code block."})
                continue
            code = patched
        else:
            code = base.extract_code(reply)
        if code is None:
            rec["history"].append({"turn": turn, "prompt_tokens": pt, "completion_tokens": ct,
                                   "outcome": "no-code-block",
                                   "finish_reason": usage.get("finish_reason")})
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content":
                             "No fenced code block was found in your reply. Reply with the "
                             f"complete program in one ```{base.FENCE[arm]} code block."})
            continue

        program.write_text(code, encoding="utf-8")
        (tdir / "final.txt").write_text(code, encoding="utf-8")

        ok, diags = base.clause_check(program) if arm == "clause" else base.py_check(program)
        if not ok:
            if turn == 1:
                rec["diagnostics_initial"] = len(diags)
            rec["history"].append({"turn": turn, "prompt_tokens": pt, "completion_tokens": ct,
                                   "compiles": False, "diagnostics": len(diags)})
            messages.append({"role": "assistant", "content": reply})
            if state.mode == "diff":
                pending_diff = True
                messages.append({"role": "user", "content": state.prompt(
                    [d.to_json() if hasattr(d, "to_json") else d for d in diags], "")})
            else:
                messages.append({"role": "user", "content": base.compile_feedback(arm, diags)})
            continue

        if rec["turns_to_compile"] is None:
            rec["turns_to_compile"] = turn
            rec["tokens_to_compile"] = total

        failures, errors = grade(arm, program, task["fixtures"])
        n_bad = len(failures) + len(errors)
        rec["history"].append({"turn": turn, "prompt_tokens": pt, "completion_tokens": ct,
                               "compiles": True, "wrong": n_bad})
        if n_bad == 0:
            rec["passed"] = True
            rec["turns_to_green"] = turn
            rec["repair"] = state.record()
            rec["tokens_to_green"] = total
            break
        rec["failure_rounds"] += 1
        messages.append({"role": "assistant", "content": reply})
        messages.append({"role": "user", "content": verdict_feedback(
            arm, failures, errors, len(task["fixtures"]))})

    rec["repair"] = state.record()
    return rec


def verdict_feedback(arm: str, failures: list[dict], errors: list[dict], total: int) -> str:
    fence = base.FENCE[arm]
    parts = []
    if errors:
        first = errors[0]
        parts.append(f"Running the program on `{first['id']}` failed:\n\n{first['error']}")
    if failures:
        lines = "\n".join(f"  {f['id']}: expected {f['expect']}, got {f['got']}" for f in failures)
        parts.append("The verdict is wrong on "
                     f"{len(failures) + len(errors)} of {total} test requests:\n\n{lines}")
    return "\n\n".join(parts) + f"\n\nReply with the complete corrected program in one ```{fence} code block."


# ---------------------------------------------------------------- summary

def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else round((xs[n // 2 - 1] + xs[n // 2]) / 2, 1)


def _agg(rows: list[dict]) -> dict:
    n = len(rows)
    passed = [r for r in rows if r["passed"]]
    first = sum(1 for r in passed if r["turns_to_green"] == 1)
    return {
        "trials": n,
        "passed": len(passed),
        "pass_rate": round(len(passed) / n, 4) if n else 0.0,
        "first_try_passes": first,
        "first_try_rate": round(first / n, 4) if n else 0.0,
        "median_turns_to_green": _median([r["turns_to_green"] for r in passed]),
        "median_tokens_to_green": _median([r["tokens_to_green"] for r in passed]),
        "median_diagnostics_initial": _median(
            [r["diagnostics_initial"] for r in rows if r["diagnostics_initial"] is not None]),
        "empty_replies": sum(r.get("empty_replies", 0) for r in rows),
    }


def summarise(out_dir: Path) -> dict:
    rows = [json.loads(line) for line in
            (out_dir / "results.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    tier_of = {e["id"]: e["tier"] for e in load_manifest()["tasks"]}

    bucket: dict[tuple[str, str, str], list[dict]] = {}
    for r in rows:
        bucket.setdefault((r["task"], r["arm"], r["model"]), []).append(r)
    groups = []
    for (task_id, arm, model), rs in sorted(bucket.items()):
        g = {"task": task_id, "tier": tier_of.get(task_id, "?"), "arm": arm, "model": model}
        g.update(_agg(rs))
        groups.append(g)

    bucket2: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        bucket2.setdefault((r["arm"], r["model"]), []).append(r)
    overall = []
    for (arm, model), rs in sorted(bucket2.items()):
        g = {"arm": arm, "model": model}
        agg = _agg(rs)
        agg.pop("median_diagnostics_initial", None)
        g.update(agg)
        g["by_tier"] = {t: {"passed": sum(1 for r in rs if r["tier"] == t and r["passed"]),
                            "trials": sum(1 for r in rs if r["tier"] == t)}
                        for t in TIERS if any(r["tier"] == t for r in rs)}
        overall.append(g)

    ref_bytes = (EVAL / "language-reference.md").read_bytes()
    summary = {"schema": "suite-summary/v1", "trials": len(rows),
               "reference_sha256": hashlib.sha256(ref_bytes).hexdigest(),
               "reference_bytes": len(ref_bytes),
               "tasks": [{"id": e["id"], "tier": e["tier"]} for e in load_manifest()["tasks"]],
               "groups": groups, "overall": overall}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    return summary


def print_summary(summary: dict) -> None:
    print(f"{'arm':<7} {'model':<28} {'n':>3} {'pass':>7} {'pass@1':>7} {'p@1%':>5}")
    print("-" * 62)
    for g in summary["overall"]:
        print(f"{g['arm']:<7} {g['model']:<28} {g['trials']:>3} "
              f"{g['passed']:>3}/{g['trials']:<3} {g['first_try_passes']:>3}/{g['trials']:<3} "
              f"{g['first_try_rate'] * 100:>4.0f}%")


# ---------------------------------------------------------------- modes

def run(args: argparse.Namespace) -> int:
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    all_tasks = tasks()
    if args.tasks and args.tasks != "all":
        wanted = {t.strip() for t in args.tasks.split(",") if t.strip()}
        all_tasks = [t for t in all_tasks if t["id"] in wanted]
        if not all_tasks:
            print("no matching tasks", file=sys.stderr)
            return 1
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    log = (out_dir / "results.jsonl").open("a", encoding="utf-8")
    for task in all_tasks:
        for arm in arms:
            for model in models:
                for trial in range(1, args.trials + 1):
                    t0 = time.time()
                    rec = run_trial(task, arm, model, trial, out_dir, args.max_turns,
                                    args.temperature, args.max_tokens, repair_protocol=args.repair)
                    rec["seconds"] = round(time.time() - t0, 1)
                    log.write(json.dumps(rec) + "\n")
                    log.flush()
                    print(f"[{task['id']:<18}] {arm:<6} {model:<26} t{trial}: "
                          f"passed={rec['passed']} turns={rec['turns']} "
                          f"({rec['seconds']}s)")
    log.close()
    summary = summarise(out_dir)
    print_summary(summary)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true",
                    help="validate the suite and run both reference solutions on every fixture")
    ap.add_argument("--run", action="store_true", help="run live trials")
    ap.add_argument("--summarise", metavar="DIR", help="summarise an existing results directory")
    ap.add_argument("--tasks", default="all", help="comma-separated task ids (default all)")
    ap.add_argument("--arms", default="clause,python")
    ap.add_argument("--models", default="deepseek-v4.1-flash:cloud")
    ap.add_argument("--trials", type=int, default=1)
    ap.add_argument("--repair", choices=("diff", "full"), default="full",
                    help="repair protocol. Default is full (a corrected program each turn): "
                         "the paired measurement in eval/RESULTS.md found one diff attempt "
                         "outcome-neutral and cost-neutral on real defects. diff is kept "
                         "and tested; it only pays on single-token defects.")
    ap.add_argument("--max-turns", type=int, default=6)
    ap.add_argument("--temperature", type=float, default=0.4)
    ap.add_argument("--max-tokens", type=int, default=32000,
                    help="completion budget per turn; 16k truncated long programs mid-write")
    ap.add_argument("--out", default=str(EVAL / "results" / "suite"))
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
