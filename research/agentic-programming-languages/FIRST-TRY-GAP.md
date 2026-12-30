# Where the 20 points go: the clause first-try gap, classified

Research note for `datamathcode/clause`, 2026-12-28. Companion to `REPORT.md`
and `BENCHMARKS.md`.

The 3-trial suite run (`eval/results/suite-2026-12-28-3t/`: 8 tasks × 2 arms ×
7 models × 3 trials) put **clause at 55% pass@1 against Python's 75%**
(92/168 vs 126/168), with both arms at ~94% solved inside the 6-turn repair
cap (158/168 vs 157/168).[^suite] This note asks where the first-try gap is,
by re-reading the stored first submissions, and what the field's published work
and open issues say to do about it.

## Method

Each trial's raw replies are stored at
`eval/results/suite-2026-12-28-3t/transcripts/<task>/<arm>-<model>-t<n>/turn-1.txt`.
Every clause first-try miss (76 of 168 clause trials) was replayed: the first
reply through the same `extract_code` the harness uses, then through the
checker, and where it compiled, through the task's fixtures. No new model
calls. The counts below are exact for this run; they are not a sample.

## Classification of the 76 clause first-try misses

| category | misses | what the transcript shows |
|---|---:|---|
| decode shape: `enum Request` vs bare object | 26 | `D1001 $: missing kind` — all 26; 46 of the 76 miss-programs declared `enum Request` |
| effect-row syntax guessed | 11 | `approval-threshold` only: `with approval`, `effect approval`, `approval =`; the reference never shows `[approval]` |
| hyphenated program name | 10 | `program seat-gate`, `program deploy-window` — copied from the task id |
| redeclared prelude name | 7 | `E2006` `Reason` / `Verdict` is reserved by the prelude |
| `Some` field name | 3 | `E2041` unknown field `approver` on `Some` (the field is `value`) |
| ordinary syntax / type slips | 16 | one-off `E1001` / `E3001` / `E2005` / `E4002` |
| no code block | 3 | prose instead of a fenced program |
| compiled, wrong verdict | 0 | — |

**57 of the 76 misses (75%) are reference- and task-spec artifacts**, 16 are
ordinary slips, 3 are missing code blocks, and **0 are logic errors**. Every
compiled-and-failing first submission (26) failed at **decoding**; none failed
on a verdict rule. The pass@1 gap is 34 trials (126 − 92) — smaller than the
artifact bucket.

## What the gap is not

- **Not rule logic.** No first-try submission compiled and returned a wrong
  verdict. When the type shapes matched the fixtures, the logic passed.
- **Not the fixed cost of an English specification.** VeraBench's Vera NL arm
  (English-only spec, infer types and write the body) scores 92.3% against
  Python's 96.7% (−4.4 pp), while Vera's spec-given arm is +2.0 pp (98.7 vs
  96.7).[^vera] Our gap is ~4.5× the NL-arm cost.
- **Not the repair loop.** Six repair turns take both arms to ~94%.

## What the gap is

1. **The decoder contract is undocumented.** `eval/language-reference.md`
   (5,824 bytes, the clause arm's reference) has no decoding section. It never
   says a `record` decodes from a plain object, an `enum` from an object with a
   `kind` field, an `Option` from `null` or the inner value, a brand from a
   string checked by its refinement. Its single complete program is
   `enum Request` — the prior models copied into tasks whose fixtures are bare
   objects. 26 misses, one cause: `D1001 $: missing kind`.
2. **The reference is one language version stale.** It says `lang 1` and never
   mentions effect rows. `clause reference --json` lists
   `effects: ["approval"]` and `langs: [1, 2]`, but has no syntax key — nothing
   states that the row is written `rule f(r: Request): Verdict [approval] = …`
   after the return type, and that every rule that can return `NeedsApproval`,
   or call one that can, must declare it. 11 guesses.
3. **The task ids are not identifiers.** Four task names contain hyphens and
   models copied the heading into `program seat-gate` (E1001 at the first
   declaration). 10 misses.
4. **Reserved names are not listed as reserved.** The reference shows the
   prelude in full but does not say `Reason` and `Verdict` cannot be
   redeclared. 7 misses (E2006).
5. **`Some` has one field named `value`** (`Some { value: x }`); 3 misses
   (E2041).

## What the field says

For context, how the class compares to Python on the numbers its own pages
report (accessed 2026-12-28):

| language / benchmark | metric | vs Python |
|---|---|---:|
| Vera — VeraBench, 60 problems, 9 models | % solved, single run, spec given | +2.0 pp (98.7 vs 96.7; TypeScript 99.7) |
| Vera NL — same benchmark | % solved, English spec only | −4.4 pp (92.3 vs 96.7) |
| AILANG — own dashboard, latest v1.6.4 | pass rate | +1.6 pp (95.7 vs 94.1) |
| AILANG — PyLang, 251 problems | first-try pass | −14 pp; −5…−7 after one repair turn |
| clause — suite, 8 tasks × 7 models × 3 trials | pass@1 (single submission) | −20 pp (55% vs 75%) |
| clause — same run | solved within the 6-turn cap | +1 pp (94% vs 93%) |

The published results and open issues line up with that reading:

- **PyLang — "Syntax Without Semantics" (COLM 2026).** On an unseen language,
  Python outperforms the new language by up to 19% across configurations;
  fine-tuning quickly teaches syntax but does not transfer semantic
  competence; no intervention (multi-task learning, preference tuning, code
  infilling, latent-space objectives) closed the gap. An LLM judge finds
  frontier models pick the *identical algorithm* to Python 80% of the time,
  yet cannot translate it into working code — the "implementation fidelity
  gap".[^pylang]
- **AILANG on PyLang.** Capable models trail Python by 14 points first try,
  and by 5–7 after one repair turn — with a **123.4 KB teaching prompt** as
  the language's specification. Their page warns that documentation size
  differs across languages (PyLang's interpreter spec is ~21 KB).[^ailang]
- **AILANG prompt discipline.** Prompts are versioned snapshots with IDs and
  SHA-256 hashes (`ailang prompt --version`), because the prompt is part of the
  measurement: "these prompts teach AI models how to write correct AILANG code
  without relying on training-data priors."[^ailangprompts] The open issues are
  prompt bugs: the prompt says seconds where the runtime is milliseconds
  (#1618), and an undocumented stdlib gap means "models invent it
  constantly; add it or document the absence" (#2146).[^ailang1618][^ailang2146]
- **VeraBench #121 (open).** Under-specified ADT problems are graded
  inconsistently across languages: the "description_neutral" text must specify
  the shape the test cases assume, because a model that reads the description
  correctly is still marked wrong. That is exactly our `Request` shape gap.
  VeraBench also states that its 60-problem benchmark is saturating.[^vera121]
- **Repair works, and is not the lever here.** The suite's own 6-turn loop takes
  clause 55% → 94%; AILANG's PyLang page reports the same shape (one repair
  turn, −14 → −5…−7) and the compiler-feedback literature (Trellis) is the case
  for measuring turns-to-green at all.[^ailang]

## Ways forward — a pre-registered programme

Each phase is one lever, measured on the same 336-cell grid (7 models × 3
trials × 8 tasks × 2 arms), paired by (task, model, trial).

**Phase 0 — reference and task hygiene (this branch, no language change).**

1. Each `eval/tasks/<id>/task.md` states the wire shape (`record Request`; for
   HAS-SOP-001 the `enum Request` with its `kind`), and names a valid program
   identifier (`seat_gate`, not `seat-gate`).
2. `eval/language-reference.md` refreshed to `lang 2`: the decoding table, the
   effect-row syntax with an example, reserved prelude names, the identifier
   rule.
3. Gates: a test that every `lang`, `effect`, refinement and builtin in
   `clause reference --json` is documented in the reference; `--selftest`
   validates the request-shape and program-name statements in every task;
   suite summaries carry `reference_sha256` + `reference_bytes`.

**Phase 1 — pre-registered re-measure.** Re-run the same grid. Predictions
before running:

- H1: the five artifact categories fall to ~0 (they were 57/76 misses).
- H2: clause pass@1 rises from 55% to at least Python's 75%; solved within the
  cap stays ≥93%.
- If H2 fails, do not add a second documentation fix — move to Phase 2 and
  revisit the diagnosis.

**Phase 2 — only if the gap remains.** Make diagnostics teach (the `fix`
machinery already exists): a hint for `E1001` after an effect keyword
(`with`, `effect`) pointing at `[approval]`; `E2006` suggesting a rename;
`E2041` on `Some` suggesting `{ value: … }`; a hyphen in a `program` name
suggesting `_`. Then, as an explicit experiment rather than a hunch: decoder
ergonomics (e.g. should a single-variant enum decode a bare object? — a
spec/lang change, only with evidence), and what reference size buys
(5.8 KB now vs AILANG's 123 KB).

**Phase 3 — suite growth.** 8 tasks → 30+, with the task-authoring rules
Phase 0 encodes (wire shape stated, identifier-safe names, fixtures cover every
branch), then a fresh baseline. Keep the dated runs.

## Caveats

- One run: 7 models, 3 trials per cell, 8 tasks. The classification is exact
  for this run's transcripts, not a population estimate.
- The artifact categories were assigned from the first diagnostic; a trial can
  have several (e.g. a hyphen program name and an enum Request).
- Phase 1 was run on 2026-12-29; its outcome is recorded below. The
  predictions above were written before it ran and are unchanged.

## Phase 1 outcome (2026-12-29)

`eval/results/suite-2026-12-29/`: the same 336-cell grid on `main` after PR #7,
with the refreshed reference (`reference_sha256
6c5559e76bdf65d99bd3d65297a67cc5cbea1ebabb2a600dfee3352414d1b83a`, 8,151 bytes)
and the rewritten task texts.

- **H1 met.** The five artifact categories fall from 57 of 76 first-try misses
  to 3 of 32 — only `E2006` prelude-name redefinition remains: decode-shape 0
  (was 26), effect-row guesses 0 (was 11), hyphen program names 0 (was 10),
  `Some` field name 0 (was 3), prelude name 7 -> 3.
- **H2 met as written.** Clause pass@1 136/168 (81.0%) against Python 130/168
  (77.4%), and solved within the cap 165/168 (98.2%) vs 153/168 (91.1%).
  Clause's mean turns to green fell 1.82 -> 1.25.
- **The head-to-head carries a confound.** Python's total is pulled down by
  `nemotron-3-ultra` collapsing on Python (9/24 solved, 0/24 pass@1; 14/24
  solved in the previous run). Excluding that model: clause 120/144 (83.3%)
  vs Python 130/144 (90.3%) — Python still ahead by ~7 points on six models.
  Clause is ahead on pass@1 in 3 of 7 models (deepseek, mistral, nemotron).
- **Frontier remains the gap.** Clause pass@1 by tier: smoke 56/63 (89%), core
  37/42 (88%), stretch 37/42 (88%), frontier 6/21 (29%); Python frontier
  18/21 (86%).
- **The 32 remaining clause first-try misses are no longer reference-shaped:**
  5 no code block, 3 `E2006` prelude-name redefinition, 3 `E3001` `List<T>` vs
  `Text`, 2 `D1004` brand refinement, 2 `E1001` `;` at EOF, 2 `E2001` unknown
  name `author`, 2 `E2005` `Change` pattern missing `rollback`, 12 one-off
  syntax/type slips; 0 decode-shape, 0 logic errors.
- **Next lever is not another doc fix:** frontier is an authoring-difficulty
  problem (HAS-SOP-001), and the remaining misses are ordinary language-learning
  noise across models; Phase 2 (diagnostic hints) and a larger suite are the
  candidates.

[^suite]: `eval/results/suite-2026-12-28-3t/summary.json` and `eval/RESULTS.md`.
[^vera]: https://github.com/aallan/vera-bench — VeraBench; Vera 98.7%, Vera NL 92.3%, Python 96.7%, TypeScript 99.7% (mean over 9 models, v0.0.18).
[^pylang]: https://arxiv.org/abs/2605.15607 — Kumar et al., "Syntax Without Semantics: Teaching Large Language Models to Code in an Unseen Language" (COLM 2026).
[^ailang]: https://ailang.sunholo.com/docs/benchmarks/pylang — AILANG on PyLang (third-party, updated 2026-12-03).
[^ailangprompts]: https://ailang.sunholo.com/docs/prompts — AILANG: AI prompts (versioned teaching prompt).
[^ailang1618]: https://github.com/sunholo-data/ailang/issues/1618 — prompt/runtime drift and other friction.
[^ailang2146]: https://github.com/sunholo-data/ailang/issues/2146 — non-exhaustive match; missing stdlib; "models invent it constantly".
[^vera121]: https://github.com/aallan/vera-bench/issues/121 — under-specified ADT problems graded inconsistently across languages.
