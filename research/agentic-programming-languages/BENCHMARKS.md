# How the class benchmarks itself: what a clause dashboard should show

Research note for `datamathcode/clause`, 2026-12-28. Companion to `REPORT.md`.

The question: `eval/` is about to get a dashboard. What do the languages in this
class actually use as benchmarks, so the page is not built on a guess?

## What the class publishes

The field converges on one shape: a fixed task suite in the new language, the
same model writing the same tasks in an incumbent language, graded pass@1, with
per-problem raw results and a generated dashboard. Two variants sit beside it:
performance receipts (Blood) and adopted third-party suites (AILANG).

### VeraBench (Vera) — solved-rate on 60 problems, four arms

- 60 problems across **five difficulty tiers**; 9 models, 3 providers; measured
  against Vera v0.1.8; VeraBench v0.0.18.[1]
- Four arms per model: **Vera** (full specification given — signature and
  contracts — body only), **Vera NL** (problem in English only: infer types,
  write contracts, write body), **Python**, **TypeScript**.[1]
- Grading: **% solved** = the model wrote code, it compiled, it ran, and the
  output matched. A refusal, compile failure, crash and wrong answer all count
  the same way, as not solved. Single run per model, no pass@k. With 60 graded
  problems one problem is worth 1.7pp.[1]
- Saturation is stated on the page: TypeScript scores 100% for 8 of 9 models,
  which "says more about the benchmark itself"; the Vera NL column is the only
  one with spread (87–97%).[1]
- Extra slices: zero-training-data comparison (Vera 98.2%, AILANG 96.8%,
  Aver 92.4% on a five-model subset), reasoning mode, refusals, and **what the
  contracts cannot see** — of 539 compiling programs, 6 (1.1%) compiled and
  satisfied their contracts and were still wrong.[1]
- Reporting: one JSONL line per problem attempt (incremental, so a stopped run
  is still reportable); `vera-bench report results/` emits a summary table with
  per-tier and per-problem detail; charts from `scripts/plot_results.py`;
  result files are generated artefacts, not checked in.[1]
- Prior art it names: HumanEval (164 problems), MBPP (974), DafnyBench (782).[1]

### AILANG — a dashboard on every release, plus third-party suites

- Own dashboard: **33 tasks × 8 frontier models × 3 modes** (zero-shot,
  self-repair, full-agentic) on every release. The public page (2026-12-25)
  reports 81 saved snapshots, 1,941 saved runs at v1.6.4, 24-model ELO, and
  cost per solved task.[2]
- Task tiers: smoke / core / stretch / frontier / long-frontier with examples;
  the suite has a public **change log** ("changes to the benchmark suite (14)") —
  the benchmark is versioned alongside the language.[2]
- Comparability rules are printed: only models with ≥20 runs on the current
  release are ranked together; historical and provisional rows are separate;
  harness failures are not measurements; `—` means "not measured", a measured
  zero is shown as zero; direct-model and coding-agent scores never share a
  leaderboard.[2]
- **Third-party benchmarks** page: four independent suites run unchanged with
  AILANG added beside Python — EsoLang-Bench (80 problems, 5 esoteric languages,
  6 withheld tests per problem), PyLang (251 Codeforces problems, 468 withheld
  tests), Tessera (8 hidden adversarial tapes, 3× deterministic replay, 13
  mutants), PLE-Bench (29 long-horizon engineering tasks, blind grading).[3]
  "Standard" mode is one call plus one repair turn.[3]
- Cost per solved task includes failed attempts; metered, list-price and free
  runs are kept apart.[2]

### Blood — performance receipts, zero hand-typed numbers

- `anomalyco/blood-benchmarks` exists to prove Blood against Rust, C, C++, Go
  and Rattle rivals. Its contract: **zero hand-typed numbers** — every published
  number must come from raw `bbench` JSON receipts under `results/<version>/`
  via `harness/gen_site.py` and `harness/gen_charts.py`, with `--check` run
  before committing.[4]
- Tiers kept separate (strict-1to1, idiomatic-safe, simd-specialized);
  interleaved locked runs; a statistical verdict (Faster / Inconclusive /
  Bimodal); a win requires verified output parity by hash.[4]
- Losers are published honestly, profiled, fixed, and re-measured.[4]

### Adjacent evidence

- MoonBit is the only catalogue entry with a peer-reviewed result: an ICSE 2024
  paper on a semantics-aware token sampler.[5]
- PL-Bench: four of five agents solved ≥90 of 100 type-system metatheory
  tasks — a reasoning benchmark, not a language benchmark.[6]
- DafnyBench: verification success 68% → 96% across model generations — the
  longitudinal story VeraBench says it is copying.[1]
- Policy-language numbers: Prose2Policy 95.3% compile rate, 82.2% / 98.9%
  positive/negative test pass; policy-as-logic ~10× fewer tokens.[7]
- Mainstream agentic coding boards (Terminal-Bench 4.1, SWE-bench Pro) measure
  agents, not languages, and are not comparable.[8]
- The compiler-feedback evidence (Trellis: +13% compile, +11% test pass;
  self-repair replications) is the case for measuring turns-to-green at all.[5]

## What a credible benchmark in this class has

1. A **fixed task suite** in the language, with a published difficulty tier and a
   versioned change log (AILANG).
2. A **same-model comparison arm** in an incumbent language (Vera: Python and
   TypeScript; AILANG: Python).
3. One **pre-registered grading rule** — compile ∧ run ∧ output match; refusals,
   crashes and wrong answers all count as not solved (Vera).
4. **Per-problem raw results (JSONL)** and a generated report; every published
   number derived by script, `--check` in CI (Blood).
5. **n and the harness reported** (a 146-paper survey found harness version in
   only 15 of 325 experiments).[5]
6. Honest **saturation / comparability notes** on the page itself
   (Vera "the benchmark is saturating"; AILANG's ranking rules).
7. **Secondary metrics**: turns-to-green, tokens, cost per solved task.

## What clause measures today

`eval/` is **not** a solved-rate benchmark. It is:

- one contract (`HAS-SOP-001`), 25 fixtures, 5 models × 2 arms (clause, python)
  × 3 trials per cell, in three runs (`2026-12-28`, `-b`, `-c`) where the
  language itself changed between runs; this measures **authoring cost** —
  turns to green, first-try passes, tokens;
- `defects.py`: 16 injected semantic defects, recording whether `clause check`
  rejects them, whether the 25 fixtures catch them, whether Python's fixtures do.

It cannot say solved-rate over a task suite, pass@k, or anything comparable with
VeraBench's 60 problems. The honest page says that.

**Update, later on 2026-12-28:** the multi-task suite now exists — 8 tasks in
4 tiers in `eval/tasks/`, run by `eval/suite.py`, with a 3-trial × 7-model run
in `eval/results/suite-2026-12-28-3t/`. The classification of its first-try
gap, and the literature behind the remedies, are in `FIRST-TRY-GAP.md`. The
"should show" section above is the earlier snapshot.

## What the dashboard should show, therefore

- The measured numbers from the JSON, with n and the caveats printed on the page:
  the three authoring runs (per model × arm, per-run totals) and the
  defect-detection table (16).
- **No leaderboard, no ranking, no "solved-rate" framing, no VeraBench-style
  comparison** — the multi-task suite does not exist yet. When it does (the
  four gaps named in `eval/RESULTS.md`: defect detection, provenance, malformed
  input, edit-not-write), the page can grow a solved-rate section.
- A "how to read this" block, links to `eval/README.md` and `eval/RESULTS.md`.
- Generated from `eval/results/*/summary.json` + `eval/results/defects.json` by
  `eval/dashboard.py`, with `--check` in CI so no number is hand-typed (Blood's
  rule, scaled down).

## Sources

[1] https://github.com/aallan/vera-bench — VeraBench: a benchmark suite for LLM code generation in Vera
[2] https://ailang.sunholo.com/docs/benchmarks/performance — AILANG: Model Leaderboard (2026-12-25, v1.6.4)
[3] https://ailang.sunholo.com/docs/benchmarks/third-party — AILANG on third-party benchmarks (2026-12-03)
[4] https://github.com/anomalyco/blood-benchmarks/blob/main/AGENTS.md — Blood Benchmarks: agent & contributor contract
[5] https://agentlanguages.dev/languages/moonbit — MoonBit — agentlanguages.dev; and https://arxiv.org/abs/2605.15238 — Trellis
[6] https://arxiv.org/abs/2612.24169 — PL-Bench: Can LLM Agents Construct Mechanized Proofs of Type System Metatheory?
[7] https://arxiv.org/abs/2603.15799 — Prose2Policy; https://arxiv.org/abs/2608.11905 — Policy-as-logic
[8] https://chatoss.ai/blog/top-agentic-coding-benchmarks-december-2026 — Top agentic coding benchmarks, December 2026
