# eval — does clause cost fewer repair turns?

Issue #3: the design rests on a hypothesis that had not been measured —

> lower grammar ambiguity and machine-applicable diagnostics reduce the number of
> turns an agent needs to get a program to green.

This directory is the measurement.

## What runs

One contract (HAS-SOP-001, `task.md`), 25 request/verdict fixtures
(`fixtures/verdicts.json`), two arms:

| arm | the model writes | the checker is | a repair turn is |
|---|---|---|---|
| `clause` | `contract.clause` | `clause check` — `diags/v1` JSON (`diag/v1` entries) on stderr | the diagnostics, sent back word for word |
| `python` | `contract.py` | `python3 contract.py <request.json>` | the traceback, or the list of wrong verdicts |

Each trial is a fresh conversation. The harness takes the model's file, runs the
checker, and if it is not green sends the diagnostic back as the next user
message. It stops at the first turn that passes all 25 fixtures, or at
`--max-turns`.

Both arms get the same contract text, the same fixtures, the same model, the
same temperature and the same "be brief" instruction. The clause arm also gets
`language-reference.md` in its system prompt, because a model cannot know a new
language.

## What is recorded (per trial)

- `diagnostics_initial` — diagnostics on the first submission
- `turns_to_compile` — submissions until the checker is clean
- `turns_to_green` — submissions until all fixtures pass (`null` if never)
- `tokens_to_green` — prompt + completion tokens through the green turn
- `tokens_prompt`, `tokens_completion` — totals over every turn
- `history` — one row per turn

## Run it

```bash
python3 eval/run_eval.py --selftest      # both reference solutions pass all 25 fixtures
python3 eval/run_eval.py --run \
    --arms clause,python \
    --models deepseek-v4.1-flash:cloud,glm-5.3:cloud,kimi-k3:cloud \
    --trials 3 --out eval/results/<stamp>
python3 eval/run_eval.py --summarise eval/results/<stamp>
```

`CLAUSE_EVAL_API` overrides the OpenAI-compatible endpoint (default: the local
Ollama at `http://192.168.0.185:30068/v1/chat/completions`; no key needed).
`reasoning_effort: low` and a `--max-tokens` of 16000 are set because the hosted
models reason before they answer and a 4k budget truncates them before the code
block (`finish_reason: length`, recorded in `history`).

## Defect detection

`eval/defects.py` answers the other half of the question — not "can a model write
it" but "does the checker catch a wrong contract before any test runs":

```bash
python3 eval/defects.py --json eval/results/defects.json --md eval/results/defects.md
```

It injects 16 semantic defects into `solution.clause` and `solution.py` (dropped
rules, flipped comparisons, a removed match arm, a renamed field, a changed type,
a dropped refinement) and records, per defect, whether the clause checker
rejected it, whether the 25 fixtures caught it, and whether the Python fixtures
did. `tests/test_defects.py` runs the same benchmark in CI so the numbers cannot
drift silently. Results: `RESULTS.md` § "Defect detection".

## Multi-task suite

`eval/tasks/` holds a tiered suite — 8 tasks: 3 `smoke`, 2 `core`, 2 `stretch`
and 1 `frontier` (HAS-SOP-001). Each task is a directory with `task.md`,
`fixtures.json`, `solution.clause` and `solution.py`; `eval/tasks/manifest.json`
declares the tiers.

```bash
python3 eval/suite.py --selftest        # validate the suite; both references pass every fixture
python3 eval/suite.py --run --models deepseek-v4.1-flash:cloud --trials 3 \
    --out eval/results/suite-2026-12-28
python3 eval/suite.py --summarise eval/results/suite-2026-12-28
```

Grading is the same protocol as `run_eval.py`. `pass@1` is the first-try pass
rate; `pass_rate` counts a trial solved if it gets there within the repair-turn
cap. `eval/dashboard.py` renders the latest `suite-*/summary.json` as a
solved-rate table. The frontier task is a copy of the single-contract eval
(`task.md`, `solution.*`, fixtures); `tests/test_suite.py` fails if the copy
drifts.

The clause arm's reference is `eval/language-reference.md` (lang 2). Every
`lang`, effect, refinement and builtin in `clause reference --json` must appear
there — `tests/test_language_reference.py` gates it — and each suite summary
pins `reference_sha256` / `reference_bytes` so a run can be matched to the
reference it was given. `--selftest` also checks every `task.md` states the
request type and the program name (`research/agentic-programming-languages/FIRST-TRY-GAP.md`).

## Dashboard

`eval/dashboard.py` renders `eval/results/dashboard.html` from
`eval/results/*/summary.json` and `eval/results/defects.json` — one static,
self-contained page; every number is generated, none is typed by hand (CI runs
`python3 eval/dashboard.py --check`). It is a pilot report, not a solved-rate
leaderboard: see `research/agentic-programming-languages/BENCHMARKS.md` for what
the class benchmarks and why this page does not pretend to be one.

```bash
python3 eval/dashboard.py           # rewrite the page
python3 eval/dashboard.py --check   # exit 1 if stale
```

## Read it honestly

- A trial that never goes green is counted as unfinished (`turns_to_green: null`),
  never hidden in a median of the ones that passed.
- `tokens_to_green` includes everything the model emitted, reasoning included.
- 25 fixtures, a handful of models and three trials per cell is a pilot, not a
  verdict. It can show a large effect or nothing; it cannot settle a small one.
- The clause arm starts cold on a 5.7 KB reference; the python arm starts warm on
  several years of training data. That asymmetry is the point of the question.
