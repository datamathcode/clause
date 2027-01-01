# What the eval found

Question (issue #3): does a language built for agents to write cut the number of
repair turns a model needs, compared with Python?

Short answer: **no** — with this design and these models, Python was cheaper and
more reliable. What the eval did show is that the diagnostic loop works, and that
three concrete grammar/checker fixes, found by watching models fail, cut the
clause arm's repair turns in half.

## The setup

- One contract (`task.md`: HAS-SOP-001, 3 request kinds, 25 rules), 25 fixtures
  (`fixtures/verdicts.json`), two arms (`clause`, `python`), same model, same
  temperature (0.4), same 3 trials per cell.
- Models: `deepseek-v4.1-flash:cloud`, `glm-5.3:cloud`, `kimi-k3:cloud`,
  `mistral-large-4:cloud`, `gpt-oss:120b-cloud` — all served from the local
  Ollama endpoint, `reasoning_effort: low`, max 16000 tokens.
- The loop: the model's first answer is written to `contract.clause` (or
  `contract.py`), checked, and if not green the diagnostic goes back as the next
  user message. Max 6 turns.

## Final run — `results/2026-12-28c/`

| arm | model | passed | median turns to green | first-try passes | median tokens to green |
|---|---|---|---|---|---|
| clause | deepseek-v4.1-flash:cloud | 3/3 | 1 | 3 | 11,621 |
| clause | glm-5.3:cloud | 3/3 | 2 | 1 | 12,154 |
| clause | kimi-k3:cloud | 3/3 | 1 | 3 | 4,488 |
| clause | mistral-large-4:cloud | 3/3 | 1 | 2 | 6,798 |
| clause | gpt-oss:120b-cloud | 0/3 | — | 0 | — |
| python | all five | 15/15 | 1 | 15 | 1,723 – 4,065 |

Clause, excluding gpt-oss: 12/12 green, median 1 turn, 9/12 first-try,
9.5k tokens per trial. Python: 15/15 green, 15/15 first-try, 2.4k tokens per
trial. **Clause cost about 4× the tokens and 3 of its 12 first submissions
needed a repair; Python's needed none.**

### The one model that could not write clause

`gpt-oss:120b-cloud` failed all three trials in every run. It kept reaching for
constructs the language does not have — tuple types `List<(Text, SeatId)>`, block
comments `/* */`, the `|>` pipe, function application `deny "x" "y" [..]` — and
never adapted across six turns. Its diagnostic stayed a single `E1001` each turn.
That is a real finding about a language with invisible walls: a model can be told
"this is the whole grammar" and still be unable to leave its priors behind.

### What clause failures actually looked like

First-submission diagnostics over the 15 clause trials in the final run:

| id | n | what the model wrote |
|---|---|---|
| *(clean)* | 9 | compiled and passed first try |
| `E2041` | 8 | `Some { approver: ap, … }` — destructured `Option<Approval>` as if `Some` carried the record's fields (glm 4, mistral 4) |
| `E1001` | 3 | gpt-oss only — a unit variant used as a constructor, a missing `;` between declarations, enum field defaults |
| `E3001` | 2 | `Rule { clause: clause }` — a plain `Text` passed to a refined `Text(pat: …)` field (glm) |

The `Some` mistake was the most expensive single source of noise: one wrong
pattern produced **11–13** diagnostics before the fix (4 unknown fields, 1
missing field, 4 unbound-name uses of `ap`). That is the cascade the design
forbids in R1.

## Three runs, three fixes

Each run is the same harness and the same 15 clause + 15 python trials. Between
runs, only the fixes below changed.

| run | what changed | clause green | clause median turns | clause first-try (of 12) | clause tokens total | python green | python median turns |
|---|---|---|---|---|---|---|---|
| `2026-12-28` | v0.1.0 as published | 12/15 | 2 | 5 | 328,524 | 15/15 | 1 |
| `2026-12-28b` | unknown pattern field no longer cascades; a match arm ending in `}` needs no comma | 12/15 | 2 | 4 | 303,461 | 15/15 | 1 |
| `2026-12-28c` | a trailing `;` after a block's last expression is tolerated | 12/15 | 1 | 9 | 274,688 | 15/15 | 1 |

What each fix was responding to:

1. **Cascade suppression.** In run 1, `mistral-large-4` got 11–13 diagnostics on
   its first submission because one bad pattern also reported the field it
   displaced and every name it failed to bind. Now an unknown field binds those
   names at an error type and the derived diagnostics are not emitted: 13 → 1.
2. **Comma-free `}`-terminated arms.** `deepseek` wrote `match … { None => Deny {
   … } Some { value: ap } => … }` — brace-terminated arms without a comma (Rust's
   rule). The parser now accepts it, and a genuine missing comma says
   `expected ',` between match arms`.
3. **Trailing `;` in a block.** `glm-5.3` wrote `else Allow;` as the last line of
   a block; the parser said `expected '}', found ';'`. Now tolerated.

These were found by reading the failing programs, not by guessing. The eval paid
for itself as a diagnostic-quality loop even though it refuted the headline claim.

## Read it honestly

- **The fixes were made against these 25 fixtures.** Run 3 is the same contract
  the fixes were tuned to; there is no held-out task. Treat 9/12 first-try as an
  optimistic number for this contract only.
- **3 trials per cell, 5 models.** That is a pilot. It can show a large effect
  (Python first-try 15/15 vs clause 9/12) and it cannot settle a small one.
- **The clause arm starts cold.** It gets a 5.7 KB reference in its system prompt
  and no training data; Python gets years of it. That asymmetry *is* the question
  the issue asked — and the answer so far is that a new language starts behind.
- **The diagnostic feedback is a verbatim `diag/v1` array**, no prose added. That
  is what the format is for; the repairs above are this format working.

## What this suggests

The claim that a purpose-built grammar reduces agent repair turns is not
supported — you cannot out-syntax a language the model already speaks. Fix #1
(cascade suppression) and #3 (tolerated `;`) are not competitive advantages;
they are table stakes for being parseable at all.

The value clause can defend is the other half of the design: a decision
procedure that is total, deterministic and type-checked, where `Deny { reasons:
[] }` cannot compile and a verdict names the clause that fired. That is what
Python + JSON Schema has to be taught per repository. If that is worth a new
language, it is worth it for the guarantees, not the turn count.

## Read it as an agent language

The headline above compares clause to Python at the thing Python is for: a
program a human writes. clause is not for that. Its writer is a model, its
reader is a model, its judge is a checker. On that objective the run says
something different — and the half that matters was not measured.

| question | what the run says |
|---|---|
| Is the diagnostic enough to repair from? | Yes. In the final run 9 of 12 first submissions were green; the 3 that were not reached green after 1–2 repair turns, with the `diag/v1` array as the only feedback. |
| Can the whole language be carried in one page? | 5.8 KB of reference was enough for four of five models to produce a compiling contract. gpt-oss:120b could not enter the language at all (0/3). |
| Does the checker catch what a test suite would? | **Not measured.** The grader was 25 well-formed fixtures for both arms. |
| Does the verdict carry what an auditor needs? | **Not measured, and not asked.** `task.md` asks for allow / needs_approval / deny only. The clause arm carried `clause`, `text`, `evidence` anyway; the python arm returned a bare string. |
| Is authoring cost a problem? | Absolute numbers: 28 s vs 7 s per contract. The 4× is a ratio; the difference is 21 seconds. |

The eval was built to test a claim ("a purpose-built grammar cuts repair
turns") that the agent-language objective does not make. It measured fluency —
a property of the model, not of the language. The criteria that matter when both
writer and reader are models were not in the instrument.

### What the objective asks that the instrument missed

1. **Defect detection at zero test cost.** Inject K semantic defects into the
   reference contract (drop a rule, flip a comparison, remove a match arm, leave
   a field unset) and count how many `clause check` rejects before any fixture
   runs — and how many lines of tests Python needs to catch the same K.
   **Measured — see `defects.py` and the section below.**
2. **Provenance.** A verdict that names the clause that fired and the evidence
   it used is what the next agent consumes. That needs `task.md` to ask for
   reasons in both arms; today it asks for a verdict string only.
3. **Malformed input.** Add fixtures with an unknown field and a wrong type.
   The decoder is already in the clause contract (55 lines, 16% of it) and had
   nothing to earn.
4. **Edit, not only write.** Agents maintain contracts. Ask for a risk class to
   be added to an existing contract and measure turns to green.

### What follows for the language

- The reference is part of the language's interface. Keep the grammar
  specifiable in one page, and write it so the first guess is right: 8 of 13
  diagnostics in the final run were one prior conflict (`Some { approver: … }`),
  and gpt-oss's 0/3 was the same problem at full strength.
- The diagnostic is the only feedback an agent gets. `fix` coverage, cascade
  suppression, and a `clause check --fix` that applies the `fix` payload are
  language features, not tooling.
- Provenance is the product: a verdict is `{clause, text, evidence}`, and its
  reasons cannot be empty. Auditing another agent's contract is what clause
  exists for.
- Authoring speed is a budget, not a goal. 28 s per contract is not a problem.

## Defect detection — what the checker catches before any test runs

`eval/defects.py` injects 16 semantic defects into the reference contract
(`solution.clause`) and into the Python baseline (`solution.py`), then asks per
defect: does `clause check` reject it, does the 25-fixture suite catch it, and
does Python's suite catch it. Results in `results/defects.md`.

| class | n | clause checker | clause + fixtures | python + fixtures |
|---|---|---|---|---|
| structural (type, exhaustiveness, field) | 3 | **3 rejected, no fixtures** | 3 | 0 |
| behavioural (dropped rule, flipped comparison) | 12 | 0 | 12 | 12 |
| weakened contract (refinement dropped) | 1 | 0 | **0** | **0** |

Three findings:

1. **The checker earns its keep on structural defects.** A renamed field
   (`E2001`/`E2041`), a removed match arm (`E4001`) and a changed field type
   (`E3001`) are rejected before a single fixture runs. Python has no
   equivalent: the same edits are syntax-valid and only fail when a test
   happens to touch them.
2. **Behavioural defects are nobody's job but the fixtures'.** Dropping a rule
   or flipping `!=` type-checks in both languages; both arms were caught by the
   same 12 fixtures. A checker is not a substitute for tests, and claiming
   otherwise would be the same category error as the 4×-token headline.
3. **One defect is caught by nothing.** Dropping the refinement from
   `opaque type SeatId = Text(pat: …)` compiles, and every fixture still
   passes, because all fixture seat ids are valid. **A contract can be silently
   weakened.** That is the honest limit of the current design, and the reason
   `clause diff` (semantic diff over canonical form) is the next feature: a
   weakening should be a reviewable change, not an invisible one.

The benchmark also found a checker bug on its first run: a brand with no
refinement (`opaque type SeatId = Text;`) crashed the checker with an
`AttributeError` instead of reporting a diagnostic. Fixed (`brand_refs`), with
regression tests in `tests/test_check.py` and `tests/test_defects.py`.

## Evidence under perturbation — does a proven verdict survive an edit?

`eval/perturb.py` proves the reference contract against all 25 fixtures
(`contract_sha256 c395bd72…`), then applies two families of edits and records
three independent signals per edit: whether the canonical-form content hash moved
(the value the `verdict/v1` proof block pins as `contract_sha256`), whether
`clause diff` reports a semantic change, and how many of the 25 proven verdicts
moved. Results in `results/perturb.md`.

| edit | kind | hash moved | semantic diff | verdicts changed | python changed |
|---|---|---|---|---|---|
| N01 comment-only | neutral | no | no | 0 | — |
| N02 whitespace-only | neutral | no | no | 0 | — |
| N03 declaration reorder | neutral | **yes** | no | 0 | — |
| M01 inverted approver check | meaningful | yes | changed | 2 | 2 |
| M02 self-approval gate dropped | meaningful | yes | changed | 1 | 1 |
| M03 risk gate dropped | meaningful | yes | changed | 5 | 5 |
| M04 protected-path check dropped | meaningful | yes | changed | 3 | 3 |
| M05 refinement dropped from a brand | meaningful | yes | changed | **0** | — |
| M06 review-verdict check dropped | meaningful | yes | changed | 1 | 1 |

Three findings:

1. **Neutral edits are silent on both evidence layers.** A comment and a
   whitespace change move neither the hash, nor the diff, nor a verdict. A
   declaration reorder moves the hash but not the diff — artifact identity and
   semantic identity are different claims, and holding both tells you which kind
   of change you are looking at.
2. **Every meaningful edit is visible.** 6/6 are reported by `clause diff`; none
   is invisible to the toolchain.
3. **One meaningful edit moves no verdict.** Dropping the `pat` refinement from
   `SeatId` (M05) compiles and all 25 fixtures still pass — the same defect the
   defect benchmark calls C04. There the semantic diff is the only detector, and
   the Python baseline has no equivalent signal at all: no refinements, no hash,
   no diff.

That is the gap's claim on a small instrument: a proven verdict survives edits
that do not change meaning, and every edit that does change meaning is visible.
The limit is stated plainly — three neutral and six meaningful edits on one
contract is a start, not a benchmark.

## The frontier task — three measurements, and what the gap is made of

`has-sop-001` is the suite's frontier task and the only one where clause has
lagged in every run. Three measurements, same seven models, three trials, both
arms, all in `results/frontier/`:

| run | change | clause pass@1 | python pass@1 |
|---|---|---|---|
| `2026-12-30` | 16k budget | 8/21 (38%) | 17/21 (81%) |
| `2026-12-30-32k` | 32k budget, literal-pattern message | 12/21 (57%) | 18/21 (86%) |
| `2026-12-30-32k-r2` | + `let`/lambda messages, pattern and brand rules | **13/21 (62%)** | 18/21 (86%) |

Four changes separate the first row from the last: the reference prohibitions
for the constructs models guessed (pipe operator, anonymous record type,
`rule f: R`, qualified variant type, default field value, literal pattern), two
parser messages naming those constructs, the 32k output budget, and clause's
`len(Text)`. The gains were +2, +4, +1 — prevention saturated.

Two probes sit beside them. `frontier/max32k/` (two models, clause arm) established
that 16k *truncated* minimax: three empty replies with `finish_reason=length`, then
a stop mid-program; at 32k it solved 3/3 with no empty replies. `frontier/gptoss-hints/`
tested whether the new messages would close gpt-oss's repair loop — they did not
(1/3 solved before, 1/3 after), even though the transcript shows it acting on the
message and then failing on the next foreign construct.

**The gap is now two models.** Clause vs python pass@1 at `-r2`:

| model | clause | python | reading |
|---|---|---|---|
| deepseek-v4.1-flash | 3/3 | 3/3 | parity |
| glm-5.3 | 3/3 | 3/3 | parity |
| kimi-k3 | 3/3 | 3/3 | parity |
| mistral-large-4 | 2/3 | 3/3 | one slip |
| minimax-m3 | 2/3 | 3/3 | one slip |
| gpt-oss:120b | 0/3 | 3/3 | clause-specific |
| nemotron-3-ultra | 0/3 | **0/3** | fails in both arms |

Excluding nemotron, which never produces a first-try pass in either arm: clause
13/18 (72%) against python 18/18 (100%). The five missing trials are gpt-oss
(−3), mistral (−1) and minimax (−1).

The eight remaining clause misses: gpt-oss three (`Request.Handoff` again — the
message names it, an anonymous record type, a missing `;`), nemotron three (one
compiles-but-wrong, two syntax), mistral one (a `Change` pattern without
`rollback`), minimax one (a non-exhaustive `match`). No reference-shaped class
survives: every one now has a diagnostic or a reference sentence, and the models
that keep missing are not reading them.

Read the frontier number as this table, not as a headline. Three models are at
parity, two are one slip away, one is clause-specific, and one fails in both
arms. The remaining structural cost on the language side is length — the
reference contract is 199 lines in clause against 73 in Python for the same
decision procedure — which is the subject of its own note.

## Two large contracts — and how noisy twenty-one trials are

`results/frontier/two-contracts-2026-12-31/`: `has-sop-001` **and** `release-gate`, seven
models, three trials, both arms, 84 trials. The second contract was added because
one large task could not separate "long programs slip" from "this contract is
hard".

| arm | both contracts | has-sop-001 (199 lines) | release-gate (183 lines) |
|---|---|---|---|
| clause | 23/42 (55%) | 10/21 (48%) | 13/21 (62%) |
| python | 35/42 (83%) | 17/21 (81%) | 18/21 (86%) |

**The deficit is two models, on both contracts.** Of the twelve missing trials,
ten belong to `gpt-oss` (−5) and `glm` (−5); `mistral` accounts for two and
`minimax` one, with `deepseek` and `kimi` at parity and `nemotron` ahead of its
Python arm by one. Neither failing model fails one contract and passes the other —
the same two models miss both large contracts, in different domains. That is what
"large program" predicts and what "this particular contract is hard" does not.

**The run-to-run noise is larger than the effects we were reading.** Clause on
`has-sop-001` scored 13/21 (62%, CI 41–79%) in `frontier/2026-12-30-32k-r2` and
10/21 (48%, CI 28–68%) here, on identical code. The intervals overlap almost
completely, so that pair of numbers cannot support a claim in either direction —
and neither could the earlier "+1 trial" reading of the round-2 prevention work,
which sat inside exactly this band.

What survives the noise:

- the pooled comparison — clause 23/42 (55%, CI 40–69%) against python 35/42
  (83%, CI 69–92%) — is a gap that the intervals just about separate;
- the per-model picture, because it repeats across both contracts in the same run;
- and every claim about a single contract at three trials does not.

The fix is methodological, not rhetorical: report intervals with every number,
and stop quoting per-run deltas at n=21. If a prevention change is to be measured,
it needs ten trials per cell, or a paired design over the same fixtures, before
its effect can be told apart from the noise band this run measured directly.

## Three contracts — the length curve

`results/frontier/three-contracts-2026-12-31/`: the same seven models, three
trials, both arms, on three contracts of deliberately different size.

| contract | clause lines | clause pass@1 | python pass@1 |
|---|---|---|---|
| `retention-gate` | 98 | 17/21 (81%, CI 60–92) | 18/21 (86%, CI 65–95) |
| `release-gate` | 183 | 12/21 (57%, CI 37–76) | 17/21 (81%, CI 60–92) |
| `has-sop-001` | 199 | 11/21 (52%, CI 32–72) | 18/21 (86%, CI 65–95) |

**Clause's first-try rate falls with program size; Python's does not.** 81 → 57 →
52 across 98 → 183 → 199 lines, against 86 → 81 → 86 for the baseline arm. The
98-line and 199-line intervals just separate (60–92 against 32–72); the two large
contracts do not differ from each other, which is what a size effect looks like
when the domain is held roughly constant and only length changes.

Two models make the shape easy to see, and one breaks it:

| model | 98 lines | 183 lines | 199 lines |
|---|---|---|---|
| `glm-5.3` | 3/3 | 1/3 | 0/3 |
| `minimax-m3` | 3/3 | 2/3 | 2/3 |
| `gpt-oss:120b` | **0/3** | 0/3 | 0/3 |
| `deepseek`, `kimi` | 3/3 | 3/3 | 3/3 |
| `mistral-large-4` | 3/3 | 3/3 | 3/3 |
| `nemotron-3-ultra` | 2/3 | 0/3 | 0/3 |

`glm` tracks length exactly (3 → 1 → 0). `gpt-oss` is flat at zero **even at 98
lines**, so its defect is not length at all — it cannot follow the grammar at any
size, and it is the reason the aggregate understates the size effect. Removing it
from both arms, clause goes **17/18 (94%) → 12/18 (67%) → 11/18 (61%)** while
Python stays 15/18 → 14/18 → 15/18 (83% → 78% → 83%).

**So the length note's open question is answered, and one of its conclusions
needs revising**: with a single large task, "long programs slip" could not be
separated from "this contract is hard". With three sizes it can. Length costs
clause first-try success and does not cost Python any. What that does *not* change
is the note's remedy analysis — the lines are 24% ceremony and the rest is the
evidence payload — so the way to shorten is the interface, not a grammar diet.

### The mechanism: glm's own output size predicts its misses

`glm-5.3` is the cleanest natural experiment in the run — one model, one grammar,
three contracts. Its median turn-1 program was 70 lines at `retention-gate`
(0 misses in 3 trials), 92 at `release-gate` (2 in 3) and 104 at `has-sop-001`
(3 in 3). All five misses are local compile errors, and every one was repaired in
exactly one turn from the diagnostic alone:

| contract | turn-1 lines | diagnostic | repaired in |
|---|---|---|---|
| has-sop-001 t1 | 104 | `E3013` — `NeedsApproval` needs the `[approval]` effect | 1 turn |
| has-sop-001 t2 | 94 | `E3001` — `Text` where a refined brand is required | 1 turn |
| has-sop-001 t3 | 121 | `E2001` — unknown name `approver` | 1 turn |
| release-gate t1 | 92 | `E3001` — `Text` where a refined brand is required | 1 turn |
| release-gate t3 | 87 | `E1001` — expected field name, found `.` | 1 turn |

Not one is a misreading of the contract. Every miss is a single token or a single
piece of ceremony in a long program, and the diagnostic was sufficient to fix it
on the next turn.

### First-try skill and repair skill are different axes

| model | pass@1 | solved | median turns to green |
|---|---|---|---|
| deepseek-v4.1-flash, kimi-k3, mistral-large-4 | 9/9 | 9/9 | 1.0 |
| minimax-m3 | 7/9 | 9/9 | 1.0 |
| glm-5.3 | 4/9 | 9/9 | 2.0 |
| nemotron-3-ultra | 2/9 | 8/9 | 2.0 |
| gpt-oss:120b | 0/9 | 3/9 | 3.0 |

Two models with poor first tries — `glm` at 4/9 and `nemotron` at 2/9 — finish
9/9 and 8/9 respectively, because the diagnostic names the defect and they act on
it. `gpt-oss` alone fails to converge (3/9 solved, six turns spent). Read this as
a property of the interface: the diagnostic contract, not the language surface, is
what carries a mid-tier model from a wrong first attempt to a correct program.

## Prompt-side control: compactness is not a free lever

A single-model probe (`glm-5.3`, `has-sop-001`, five one-turn trials per condition)
suggested that asking for "the most compact correct program" lifted first-try
success from 1/5 to 4/5. The same experiment across all seven models, five trials
per cell, refutes it as a general lever:

| model | unconstrained | compact | median turn-1 lines |
|---|---|---|---|
| deepseek-v4.1-flash | 5/5 | 5/5 | 175 → 40 |
| kimi-k3 | 5/5 | 5/5 | 93 → 45 |
| mistral-large-4 | **5/5** | **1/5** | 152 → 39 |
| glm-5.3 | 1/5 | 1/5 | 105 → 43 |
| minimax-m3 | 0/5 | 1/5 | 168 → 50 |
| nemotron-3-ultra | 0/5 | 1/5 | 158 → 54 |
| gpt-oss:120b | 0/5 | 0/5 | 230 → 112 |
| **total** | **16/35** | **14/35** | — |

The instruction does compress, everywhere — 40% to 77% fewer lines — but the
compression does not buy correctness, and where it buys anything it costs
something else. Classifying each turn-1 program (does it compile, and if it
compiles does it decide correctly):

- **mistral 5/5 → 1/5**, four of five programmes no longer compiling at all: asked
  to be terse, it produced broken programs rather than shorter ones.
- **minimax 0/5 → 1/5**, but its compact programs compile *more* often and decide
  wrongly twice — compaction there traded syntax errors for dropped clauses.
- **glm and gpt-oss are unchanged**: the compact instruction shortened glm's
  programs (105 → 43 lines) with no effect on its miss rate, and did nothing at
  all for gpt-oss, which never compiles at either length.
- **deepseek and kimi hold 5/5 at 40 and 45 lines**, i.e. they can be four times
  shorter than the reference and still correct — so line count is not what makes
  them right.

**And the probe itself did not replicate.** The same model, the same compact
prompt and the same contract scored **4/5** one day and **1/5** here. A 60-point
swing between two five-trial cells of a single condition is the most direct
measurement of noise this project has, and it is why no cell this small can carry
a claim — including, it turns out, the one this section was first written to
announce.

What survives: terseness is not a free lever, and length is not a single
mechanism. For models that never miss, compaction is harmless; for models that
miss, it does not help and can hurt. The honest summary of the authoring gap is
still the model-specific one in the section above.

## The repair loop: where the leverage is, and what blocks it

Repair is the one lever the data supports: glm goes 4/9 -> 9/9 and nemotron 2/9 ->
8/9 purely by acting on diagnostics, while gpt-oss, which ignores them, never
converges. So the loop was measured directly.

**Fix coverage in real failures is 2%, and that is correct behaviour.** Of 55 stored
failing programs, running the fix loop to exhaustion makes **1** clean. An earlier
draft of this section called that spec-code drift; it is not — `E2041`, `E2001`,
`E2003`, `E2007` and `E3006` all populate `fix`, and `tests/test_fix.py` covers
them. The payloads are absent on our failures because the names are not typos:
`approver`, `action`, `target` and `rollback` are structural mistakes, and R3
("`fix` is present iff the repair is unambiguous") correctly declines them.

The audit did find a real defect in the helper. It scored candidates with
`difflib`'s similarity ratio at a 0.6 cutoff, which is length-biased: `action`
scored 0.67 against `action_taken` and would have been "repaired" into a different
field. `_nearest` now uses a bounded Levenshtein distance (≤ 2 edits, strictly
closer than every other candidate), so `nmae`→`name` still fires while
`action`→`action_taken` and `target`→`target_ref` do not. Two tests pin the
negative side of R3 — a different word, and two equally close candidates.

**And even a complete typo repair would not close the loop.** The same 82
diagnostics are dominated by `E1001` (36, syntax) and `E3001` (14, type mismatch) —
classes the spec deliberately leaves message-only because the repair is not
unambiguous. The five fix-bearing codes cover 23 of the 82.

**So the cost is re-emission, not the absence of fixes.** Every repair turn sends
the whole program back to the model. A prototype repair protocol was built where
the model is asked only for the replacement text of the diagnostic's span
(`results/experiments/repair-protocol-2026-12-31/`). It did not pay off: over three
trials per arm with glm, full re-emission solved 3/3 in 5,841 tokens and the patch
arm solved 2/3 in 9,366 — because models answer a request for "replacement text"
with a complete fenced program anyway. The same run also showed the arms swapping
places between attempts (3, 3, 2 turns against 1, 1, 2), so at n=3 this design
measures noise.

Recorded conclusion: the repair loop's next increment is to make the spec true —
populate the four missing `fix` codes with tests, and verify `--fix` on real
failures offline — and only then to spend model trials on protocol changes, at ten
trials per cell rather than three.

## The repair loop, solved: a unified diff costs 6% of a rewrite

The first-try variance of a model swamps any repair-protocol comparison — glm
passed six of six first tries in one sitting and one of five in another — so the
defect is seeded instead: take the green reference contract, inject exactly one
single-token defect of a class seen in the wild, and hand the identical broken
program to both protocols (`results/experiments/repair-seeded-2026-12-31/`).

| seeded defect | diagnostic | full rewrite | unified diff |
|---|---|---|---|
| missing semicolon | `E1001` | green, 1,837 tok | green, **126 tok** |
| `=` for `:` | `E1001` | green, 1,776 tok | green, **50 tok** |
| `evidance` for `evidence` | `E2041` | green, 1,776 tok | green, **74 tok** |
| dropped pattern field | `E2005` | green, 1,887 tok | green in 2 turns, **256 tok** |
| `decide_handof` | `E2001` | green, 1,848 tok | green, **86 tok** |
| `Text` for a brand | `E3001` | green, 1,821 tok | green in 3 turns, **911 tok**, 1 patch that did not apply |
| **total** | | **6/6 green, 10,945 tok** | **6/6 green, 1,503 tok (−86%)** |

Same success, 86% fewer completion tokens for the repair, and the saving is
mechanical: a hunk of three lines replaces a 199-line program.

This is also why the span-patch probe failed a few messages earlier and this one
does not. "Reply with the replacement text for bytes X..Y" invites a whole program —
models answered with a fenced file and cost the same as a rewrite. A unified diff is
a format they emit compactly, and it applies mechanically against exact context.
The one failure mode seen is a hunk whose context did not match (`E3001`), which
cost one extra turn and was still cheaper than rewriting.

Caveat: one model, six defects, one trial per cell. `glm` was chosen because it needs
repairs; the replication across models is the next run.

### Replication across four models, and the one that breaks

Same six seeded defects, same two protocols:

| model | full rewrite | unified diff | saving |
|---|---|---|---|
| glm-5.3 | 6/6, 10,945 tok | 6/6, 1,503 tok | **86%** |
| minimax-m3 | 6/6, 17,217 tok | 6/6, 4,122 tok | **76%** |
| mistral-large-4 | 6/6, 12,845 tok | 6/6, 4,833 tok | **62%** |
| nemotron-3-ultra | 6/6, 20,427 tok | **4/6**, 14,586 tok | 29% |
| **total** | **24/24**, 61,434 tok | **22/24**, 25,044 tok | **59%** |

Three models take the whole saving with no loss of correctness. `nemotron` is the
exception: it writes diffs that apply and are wrong, so it loses two repairs and
gains least.

A "diff first, fall back to a full rewrite when the patch will not apply" variant
was then run on `nemotron` (`results/experiments/repair-seeded-2026-12-31/fallback/`):
**4/6 green for 21,366 tokens — no better than plain diff and worse than the
rewrite.** The reason is diagnostic: its patches *do* apply (`patch_failures: 0`);
they simply do not fix the program. A fallback triggered by a failed patch never
fires, so the correct trigger is stagnation — the same diagnostic id twice in a
row — which is the rule to test next.

### The stagnation guard does not earn its place

Three arms, same six seeded defects, one trial each (`full`, `diff`, and a
`stagnation` arm that starts on diffs and switches to a full rewrite when the same
diagnostic signature repeats):

| model | full rewrite | diff | diff + stagnation guard |
|---|---|---|---|
| glm-5.3 | 6/6, 10,854 tok | 6/6, **1,641 tok** | 6/6, 11,946 tok |
| nemotron-3-ultra | 6/6, 16,489 tok | 5/6, 16,287 tok | 5/6, 18,099 tok |

The guard fired **0 times on glm and 2 times on nemotron**, and where it fired it
did not recover the lost repair: nemotron stays 5/6 and pays 11% more than plain
diff. Two further facts from the same cells:

- **Patch rejection is volatile within a model.** The `diff` arm produced zero
  patch failures on glm while the `stagnation` arm — identical prompt, identical
  first turn — produced eight. Diff repair's economics therefore depend on hunk
  validity that varies run to run, not just model to model.
- **When a patch is rejected, the retry costs a full-price turn.** Both arms end up
  near the rewrite price; the difference between them is sampling, not design.

Verdict: ship diff repair with a **single attempt and a rewrite fallback** — a rule
that is deterministic, caps the downside at one wasted turn, and needs no
diagnostic-signature bookkeeping. The stagnation guard is unnecessary complexity:
it never helped in any cell measured, and on the one model it was built for it cost
more without recovering the miss.

### End-to-end: the protocol changes the reply, not the outcome — and the noise hides the cost

`results/frontier/repair-diff-2026-12-31/`: clause arm, `has-sop-001` and
`release-gate`, seven models, three trials, with one diff attempt then rewrites.

| | baseline (full rewrite) | new (diff, one attempt) |
|---|---|---|
| solved | 37/42 | **37/42** |
| pass@1 | 23/42 | **23/42** |
| trials needing repair | 14 | 14 |
| median completion tokens, repaired trials | 5,810 | 9,065 |
| median **turn-2 reply** | 5,434 chars | **608 chars** |

Two things are true at once and must not be conflated:

- **The mechanism works.** The repair reply is an order of magnitude smaller —
  608 characters instead of a whole program — which is exactly what a diff should
  buy.
- **The aggregate cannot show it.** Total tokens came out 7% *higher*, because the
  fourteen repaired trials are **different trials in each run**, and per-trial cost
  is dominated by the turn-1 program, not the repair: `minimax` alone writes 21k–49k
  completion tokens for a single contract. Comparing unpaired subsets at n=14
  measures which trials happened to fail, not which protocol repaired them.

So this run establishes the outcome-neutrality (same solved, same pass@1) and
refutes nothing; it simply cannot price the protocol. Pricing it needs a paired
design: take the fourteen failing turn-1 programs as stored, and repair each from
the identical starting program under both protocols. That is the next measurement,
and it is the same trick that made the seeded experiment clean — only with real
defects instead of injected ones.

Also worth recording: the seeded experiment's −59% **overstates** what real defects
can save, because a one-token defect yields a one-line hunk, while a real failure in
a 200-line contract often needs a multi-line edit. The seeded number is a ceiling,
not an expectation.

### Paired repair measurement: diff repair is neutral on real defects

`results/experiments/repair-paired-2026-12-31/`: the fourteen failing turn-1
programs from the baseline run, each repaired **twice from the identical starting
program** — once by full re-emission, once by one diff attempt then rewrites (the
shipped `eval/repair.py`). Same model, same starting point, so the pair is the unit.

| | full rewrite | diff, one attempt |
|---|---|---|
| repaired to green within 4 turns | **7/14** | **7/14** |
| median completion tokens (per arm) | 6,096 | 4,724 |
| mean completion tokens (per arm) | 14,333 | 14,436 |
| paired difference, median | — | **14 tokens cheaper** |
| paired difference, mean | — | **102 tokens dearer** |
| pairs where diff was cheaper | — | **7/14** |

**Neutral on outcome, and the cost picture is a coin flip.** The per-arm medians
look like a 22% saving, but the *paired* comparison — which is the one that controls
for which program is being repaired — is a 7–7 split with a 14-token median saving
and a mean that is slightly negative, because two pairs swing hard in each
direction (`gpt-oss` saves ~1,370 twice; `nemotron` loses 5,145 once).

The seeded experiment's −59% does not transfer, and the reason is structural: a
one-token defect yields a one-line hunk, while a real failure in a 200-line contract
usually needs a multi-line edit, so the diff approaches the size of the rewrite it
replaces, before the extra instruction tokens.

Consequence: the default is `full`, with `--repair diff` kept and tested. A protocol
that is equal on outcome and equal on cost does not become the default because it
looked cheaper on an easier problem.

### Fingerprint check: the swings were our sample size, not the model

Three runs of one identical cell — `glm-5.3`, `has-sop-001`, the compact prompt,
five one-turn trials, temperature 0.2 — scored **4/5**, **1/5** and (today) **3/5**.
That spread was the basis for calling authoring "highly variable", so it was worth
asking whether the model behind the alias had changed.

**Model identity.** The gateway is Ollama and exposes manifests, so
`eval/models.json` now records, for every model the eval uses: remote model and
host, manifest digest, `modified_at`, parameter count, quantisation and context
length. All seven manifests date from 2026-10-02 or 2026-10-26 — before any of these
runs. (Caveat: these are `:cloud` models served from ollama.com, so the manifest may
not track remote weights; the digest is the closest thing available.)

**Behaviour.** If that cell's true first-try rate were 50%, then with five trials:

| observation | probability under a stable 50% model |
|---|---|
| 4 or 5 of 5 — the "great run" | 0.188 |
| 0 or 1 of 5 — the "terrible run" | 0.188 |
| exactly 3 of 5 — today | 0.312 |

All three are ordinary draws from one distribution. Nothing about them requires
drift, and five trials have *no* discriminating power: `P(>= 3/5 | true rate 50%) =
0.50`, a coin flip.

**So the variance is real but it is measurement variance.** Telling a 50% cell from
an 80% cell needs about **20 trials**; at n=5 a run can wander between 1/5 and 4/5
without anything having changed. That does not weaken the findings built on large
numbers of trials (the three-contract curve, the four-model replication), but it
does mean every "this arm moved" claim we made from five-trial cells was noise —
which is what the compact-prompt and seeded-diff results turned out to be.

Consequence for how this repo reports: a headline cell is at least 20 trials, or it
ships with its interval and no verdict attached.

### Twenty trials per model: the "parity" reading was sample size

`results/frontier/parity-20-2026-12-31/`: `has-sop-001` (199 lines), clause arm,
seven models, **twenty one-turn trials each** — the run this repository's own rule
now requires before a headline number is quoted.

| model | pass@1 | 95% CI |
|---|---|---|
| deepseek-v4.1-flash | **19/20 (95%)** | 76–99 |
| kimi-k3 | 16/20 (80%) | 58–92 |
| mistral-large-4 | 14/20 (70%) | 48–85 |
| glm-5.3 | 11/20 (55%) | 34–74 |
| minimax-m3 | 9/20 (45%) | 26–66 |
| nemotron-3-ultra | 4/20 (20%) | 8–42 |
| gpt-oss:120b | 0/20 (0%) | 0–16 |
| **aggregate** | **73/140 (52%)** | 44–60 |

**What this overturns.** The earlier per-model table on this contract — built from
three-trial cells — reported deepseek, glm and kimi all at 3/3 and described three
models "at parity". At twenty trials glm is 55% and kimi 80%, and only **deep
seek** sits near the ceiling. Of the twenty-one pairwise comparisons, ten separate:
deepseek is clear of the bottom four, and kimi, mistral, glm and minimax are each
clear of gpt-oss. **Deepseek does not separate from kimi (19 vs 16) or from mistral
(14)** — so "deepseek is the best model" is not a claim this data supports either.

**What survives.** The ordering is a smooth gradient from 95% to 0%, not a bimodal
split into capable and incapable models. `gpt-oss` at 0/20 is now solid rather than
suggestive: there is no budget or prompt condition in which it has produced a
compiling contract of this size. And the aggregate — 52% against the Python arm's
81–86% at n=21 on the same contract — is a real gap, not a rounding of a few trials.

**What it means for the story we were telling.** "Authoring is already solved for
three of seven models" was an artefact of three-trial cells. The defensible version
is narrower and less comfortable: *one* of seven models sits at the Python arm's
level on a 199-line contract; three sit between 45% and 70%; one never compiles. The
length curve (81% → 57% → 52% as contracts grow) is unaffected — it used 42 trials
per arm — but every per-model sentence built on n=3 is hereby withdrawn.

### The length lever, tested directly: it is real, and it is a middle-tier lever

`results/frontier/length-control-20-2026-12-31/` against `parity-20-2026-12-31/`.
Same domain, same brands, same style, same four rules — the control is the frontier
contract **sliced down to its `Handoff` variant**, 199 lines to **86** (−57%), all
eight surviving fixtures producing identical verdicts. Seven models, twenty one-turn
trials each, so the two runs differ only in how much contract there is.

| model | 199 lines | 86 lines | Δ | CIs separate? |
|---|---|---|---|---|
| deepseek-v4.1-flash | 19/20 (95%) | 20/20 (100%) | +1pp | no (ceiling) |
| kimi-k3 | 16/20 (80%) | 20/20 (100%) | +4pp | no |
| mistral-large-4 | 14/20 (70%) | 20/20 (100%) | +6pp | no |
| glm-5.3 | 11/20 (55%) | 8/20 (40%) | −3pp | no (noise) |
| minimax-m3 | 9/20 (45%) | **19/20 (95%)** | **+50pp** | **yes** |
| nemotron-3-ultra | 4/20 (20%) | 9/20 (45%) | +5pp | no |
| gpt-oss:120b | 0/20 (0%) | 0/20 (0%) | 0 | — |
| **aggregate** | **73/140 (52%)** | **96/140 (69%)** | **+16pp** | **yes (44–60 vs 60–76)** |

This is the first intervention in the programme to move the aggregate with
non-overlapping intervals. Three things are worth separating from it:

- **It is a middle-tier lever.** `minimax` moves from 45% to 95% — it was a model
  that could write the contract but not this much of it. `mistral`, `kimi` and
  `nemotron` move up too. Against that: **`gpt-oss` stays at 0/20 under both
  sizes**, so its failure is not length; and `glm` does not improve at all, going
  55% → 40% (inside noise, but emphatically not a gain). Size governs the middle of
  the distribution and leaves the floor where it is.
- **It is consistent with the length curve, not a contradiction of it.** 81% at 98
  lines, 57% at 183, 52% at 199; halving the frontier contract recovers 17 points.
- **The confound is stated, not hidden.** The control changes *size and concept
  count together* — one request kind instead of three, two handoffs instead of
  three rule sets. "Fewer lines" and "fewer ideas" cannot be separated by this
  task alone. Separating them needs a verbose-equivalent control: the same four
  rules, deliberately long.

**The practical reading.** A model that can author a small contract often cannot
author the same rules plus two more; so decomposition is a real lever, and it is a
lever on the *authoring* side — how a contract is scoped — rather than on the
grammar. That is the first evidence that the interface advice ("attack the
interface, not the syntax") has a measurable payoff.

### Two experiments at once: verbosity costs, decomposition mostly does not pay

`results/frontier/decomposition-20-2026-12-31/`, three tasks, seven models, twenty
one-turn trials each (420 cells).

**1. Lines or ideas? Separated.** The verbose task is the terse control's *same four
rules, same single variant, same eight fixtures*, with a spec that demands a full
evidence payload and one denial branch per field. The manipulation check comes first,
because the compact-instruction experiment taught us to distrust length demands:

| | terse spec (86-line reference) | verbose spec (126-line reference) |
|---|---|---|
| median lines the models wrote | 68 (deepseek) … 88 (gpt-oss) | **+24 median** (68→104, 88→124) |
| pass@1 | **96/140 (69%)** | **65/140 (46%)** |
| 95% CI | 60–76 | 38–55 |

Every model produced longer programs, so the manipulation held, and the intervals do
not overlap: **+24 lines of required output costs 23 points of first-try success with
the rule count held fixed.** The length lever is real on its own, not a proxy for
"more ideas".

**2. Decomposition: conditional, and it loses in aggregate — corrected.**

The first version of this comparison used a one-variant `enum Request` for every
piece, which the diagnostics later showed models mishandle (`E2002 "Change is already
declared"`, `E3009 "Request has no fields"`). The table below uses a plain
`record Request` per piece, one consistent shape, twenty trials a model per piece.

| model | handoff | change | review | joint | monolith | verdict |
|---|---|---|---|---|---|---|
| deepseek-v4.1-flash | 0.95 | 1.00 | 1.00 | 0.95 | 0.95 | neutral |
| kimi-k3 | 1.00 | 1.00 | 0.75 | 0.75 | 0.80 | neutral (slightly worse) |
| mistral-large-4 | 0.90 | 0.95 | 0.95 | **0.81** | 0.70 | **wins** |
| minimax-m3 | 0.85 | 0.95 | 1.00 | **0.81** | 0.45 | **wins** |
| nemotron-3-ultra | 0.35 | 0.70 | 1.00 | **0.24** | 0.20 | marginal win |
| glm-5.3 | 0.45 | 0.65 | 0.60 | 0.18 | 0.55 | **loses** |
| gpt-oss:120b | 0.00 | 0.00 | 0.50 | 0.00 | 0.00 | moot |
| **aggregate** | 0.64 | 0.75 | 0.83 | **0.40** | **0.52** | **loses** |

Decomposition is a product, so it beats one contract only when the **geometric mean**
of the three pieces clears the monolith's rate. That is the rule to carry, and it is
why the strong models win and the weak ones lose: `minimax` at 0.85–1.00 per piece
turns 45% into 81%, while `glm` at 0.45–0.65 turns 55% into 18%.

**2a. The request shape is not uniformly better — a correction.** The record shape
lifted the Change piece (97/140 → 105/140) almost entirely through `kimi` (+5) and
`glm` (+8), and left the others flat or one trial down. On the Handoff piece it went
the *other* way: 96/140 (69%) enum against **90/140 (64%)** record, costing
`mistral`, `minimax` and `nemotron` two trials each. So "record requests are better"
is false as a general rule; the shape interacts with the piece. What is safe to say
is narrower: a one-variant enum is a bad shape for a six-rule contract with an
`Option` field, and glm's apparent anomaly was that shape and nothing else.

**4. The floor is the brand surface, not length.** `gpt-oss` scores **0/20 on handoff
and 1/20 on change** but **10/20 on review** — and review is the only piece whose
request has no branded types (`author` and `reviewer` are plain `Text`, not `SeatId`).
That is consistent with every earlier observation of this model and points at one
construct rather than at size.

### Brand construction was the wrong target — and the reference teaches without moving the score

The hypothesis going in was that `gpt-oss` fails at brand construction, because it
scores 50% on the one piece (`Review`) whose request has no branded types. The
transcripts refute it: across **eighty** gpt-oss failures there is not one diagnostic
about a brand. The distribution of first diagnostics is:

| first diagnostic | count |
|---|---|
| a literal is not a pattern | 11 |
| `expected `;`, found `rule`` (missing declaration separator) | 10 |
| `expected `:`, found `=`` (assignment used to build a value) | 9 |
| `let` is only inside a block | 9 |
| `expected `(`, found `:`` / `Option` has no fields / `Reason` reserved | 4 / 3 / 3 |
| block comment `/* */`, tuple type, `?`, list `++`, default field value | 2 each |

The Review piece is easy for a different reason: it is a flat if-chain with no enum,
no `Option` and one rule — not because it lacks brands.

**A structural point that reframes every one-turn run.** With `--max-turns 1` the
diagnostic is never shown to the model, so parser messages cannot help. The only
lever in a one-turn run is the reference the model reads before writing. That is why
"prevention" rounds measured with repair look effective and then do nothing here.

**The intervention, and its result.** Six anti-patterns were missing from the
reference's "Not in the language" paragraph: `=` used to build a value, the missing
`;` between declarations, `/* */`, tuple types, `++`, `?`. They were added (+422
bytes) and measured on the 199-line contract, twenty trials a model:

| model | before | after |
|---|---|---|
| gpt-oss:120b | 0/20 | **0/20** |
| deepseek-v4.1-flash | 19/20 | 18/20 |
| glm-5.3 | 11/20 | 6/20 (Fisher p = 0.20) |
| nemotron-3-ultra | 4/20 | 4/20 |

No gain, no significant harm. **The text did work at the construct level** — comparing
first diagnostics on the same contract, missing `;` went 4 → 0, block comments 2 → 0,
`?` 2 → 0, tuple types 1 → 0 — while `Request.Handoff`-as-a-type went 1 → 3. The model
does not stop slipping; it reallocates its slips. Its first-try failure on a contract
this size is therefore not a documentation problem and cannot be fixed by one.

The paragraph was **reverted**. It was accurate and harmless, but a prompt that buys
nothing measurable is still weight in every request, and the lean reference is one of
the few advantages this language actually claims. The measurement above is the record
of what it did, not an argument for keeping it. What the construct-level result does
establish is worth keeping in mind for the spec: the language has ~17 distinct ways a
model can slip on a single contract, and teaching four of them changes which slip
happens rather than whether one does.

### Testing our own bias: the spec's type-shape hint

Every task here was written by the person who wrote the language, and the spec for the
199-line contract told the model the exact shape of its request type: *"In clause the
request type is an `enum Request` with one variant per `kind` … an enum is decoded from
an object whose `kind` names the variant"*. That is a structural hint no author would
get from the domain. `has-sop-001-neutral` removes that one sentence and says only that
the fields following `kind` depend on which of the three it is.

An audit of the other tasks found no comparable leak: the clause-shaped token share is
5–8% and almost all of it is backticked JSON field names (`kind`, `approval`), which
belong to the domain.

| model | hinted spec | neutralised spec | Fisher p |
|---|---|---|---|
| deepseek-v4.1-flash | 19/20 | 20/20 | 1.000 |
| glm-5.3 | 11/20 | 8/20 | 0.527 |
| nemotron-3-ultra | 4/20 | 1/20 | 0.342 |
| gpt-oss:120b | 0/20 | 0/20 | 1.000 |
| **aggregate** | **34/80 (42.5%)** | **29/80 (36.3%)** | — |

The direction is the expected one — removing a hint cannot help, and it hurts the two
mid-tier models most — but **nothing here reaches significance**, and the aggregate
moves six points on eighty trials. So the honest statement is: the bias exists, points
the way contamination should, and is too small to measure at this sample size. The
headline numbers are not inflated by the hint in any way this experiment can detect.

One consequence worth recording: the repo's own validator *enforced* the hint —
`task.md` had to contain `record Request` or `enum Request`. Testing this required
relaxing it to accept a spec that states the request *shape* (the discriminating `kind`)
instead of naming the type. A self-check that mandates one encoding quietly forbids the
control that would question it.

## Multi-task suite — first run (`results/suite-2026-12-28/`)

The tiered suite in `eval/tasks/` (8 tasks: 3 smoke, 2 core, 2 stretch, 1
frontier) was run once: one model, one trial per task per arm.

| arm | model | solved (within repair turns) | pass@1 (first try) |
|---|---|---|---|
| clause | deepseek-v4.1-flash:cloud | 8/8 | 6/8 (75%) |
| python | deepseek-v4.1-flash:cloud | 8/8 | 5/8 (62%) |

One model, one trial per cell — a smoke test of the suite, not a verdict. The
clause pass@1 misses were `spend-limit` and `approval-threshold` (which reached
green after repair turns). `eval/suite.py` computes per-tier rates and
`eval/dashboard.py` renders them.

The 76 clause first-try misses of the 3-trial, 7-model run were classified from
the stored transcripts (57 of 76 are reference/task-spec artifacts; 0 are logic
errors): see
[`research/agentic-programming-languages/FIRST-TRY-GAP.md`](../research/agentic-programming-languages/FIRST-TRY-GAP.md).

## Multi-task suite — 3 trials, 7 models (`results/suite-2026-12-28-3t/`)

8 tasks x 2 arms x 7 models x 3 trials = 336 trials. `solved` = green within the
6-turn repair cap; `pass@1` = green on the first submission.

| arm | model | solved | pass@1 |
|---|---|---|---|
| clause | deepseek-v4.1-flash:cloud | 23/24 | 19/24 (79%) |
| clause | kimi-k3:cloud | 23/24 | 19/24 (79%) |
| clause | mistral-large-4:cloud | 24/24 | 16/24 (67%) |
| clause | nemotron-3-ultra:cloud | 24/24 | 15/24 (62%) |
| clause | glm-5.3:cloud | 22/24 | 11/24 (46%) |
| clause | minimax-m3:cloud | 23/24 | 11/24 (46%) |
| clause | gpt-oss:120b-cloud | 19/24 | 1/24 (4%) |
| python | kimi-k3:cloud | 24/24 | 24/24 (100%) |
| python | deepseek-v4.1-flash:cloud | 24/24 | 22/24 (92%) |
| python | mistral-large-4:cloud | 24/24 | 22/24 (92%) |
| python | glm-5.3:cloud | 24/24 | 21/24 (88%) |
| python | gpt-oss:120b-cloud | 23/24 | 18/24 (75%) |
| python | minimax-m3:cloud | 24/24 | 18/24 (75%) |
| python | nemotron-3-ultra:cloud | 14/24 | 1/24 (4%) |

| tier | clause solved | clause pass@1 | python solved | python pass@1 |
|---|---|---|---|---|
| smoke | 63/63 | 44/63 (70%) | 57/63 | 38/63 (60%) |
| core | 40/42 | 26/42 (62%) | 41/42 | 35/42 (83%) |
| stretch | 38/42 | 19/42 (45%) | 41/42 | 36/42 (86%) |
| frontier | 17/21 | 3/21 (14%) | 18/21 | 17/21 (81%) |
| all | 158/168 (94%) | 92/168 (55%) | 157/168 (93%) | 126/168 (75%) |

Both arms reach ~94% within the repair cap; the gap is first-try rate (55% vs
75%). Clause needs more turns when it misses (mean 1.82 turns to green vs 1.24).
The clause misses cluster on `approval-threshold` (18/21 first-try misses; the
lang 2 effect-row task with `Option<Approval>`) and `has-sop-001` (18/21; same
`Some { value: x }` destructuring). `gpt-oss:120b` is the single-task result in
miniature: clause 1/24 pass@1 but 19/24 solved after repair. `nemotron-3-ultra`
is the reverse on python (1/24 pass@1, 14/24 solved) while its clause arm is
24/24 solved — one model, 3 trials per cell, so read the cells not the ranking.

## Multi-task suite — Phase 1: post-Phase-0 re-measure (`results/suite-2026-12-29/`)

The same grid as above (7 models × 2 arms × 8 tasks × 3 trials = 336 trials),
run on `main` after PR #7 (Phase 0): the refreshed `eval/language-reference.md`
(lang 2, decoding table, effect-row syntax) and the task texts that state the
request type and the program name. The summary pins
`reference_sha256 6c5559e76bdf65d99bd3d65297a67cc5cbea1ebabb2a600dfee3352414d1b83a`
(`reference_bytes 8151`).

| arm | model | solved | pass@1 |
|---|---|---|---|
| clause | mistral-large-4:cloud | 24/24 | 24/24 (100%) |
| clause | deepseek-v4.1-flash:cloud | 24/24 | 23/24 (96%) |
| clause | kimi-k3:cloud | 24/24 | 22/24 (92%) |
| clause | glm-5.3:cloud | 24/24 | 20/24 (83%) |
| clause | minimax-m3:cloud | 24/24 | 19/24 (79%) |
| clause | nemotron-3-ultra:cloud | 24/24 | 16/24 (67%) |
| clause | gpt-oss:120b-cloud | 21/24 | 12/24 (50%) |
| python | kimi-k3:cloud | 24/24 | 24/24 (100%) |
| python | mistral-large-4:cloud | 24/24 | 22/24 (92%) |
| python | deepseek-v4.1-flash:cloud | 24/24 | 21/24 (88%) |
| python | glm-5.3:cloud | 24/24 | 21/24 (88%) |
| python | gpt-oss:120b-cloud | 24/24 | 21/24 (88%) |
| python | minimax-m3:cloud | 24/24 | 21/24 (88%) |
| python | nemotron-3-ultra:cloud | 9/24 | 0/24 (0%) |

| tier | clause solved | clause pass@1 | python solved | python pass@1 |
|---|---|---|---|---|
| smoke | 63/63 | 56/63 (89%) | 56/63 | 42/63 (67%) |
| core | 42/42 | 37/42 (88%) | 40/42 | 35/42 (83%) |
| stretch | 42/42 | 37/42 (88%) | 39/42 | 35/42 (83%) |
| frontier | 18/21 | 6/21 (29%) | 18/21 | 18/21 (86%) |
| all | 165/168 (98%) | 136/168 (81%) | 153/168 (91%) | 130/168 (77%) |

**Pre-registered verdict.** H1 met: the five artifact categories fall from 57
of 76 first-try misses to 3 of 32 — only `E2006` prelude-name redefinition
remains (decode-shape 0, effect-row guesses 0, hyphen program names 0, `Some`
field 0). H2 met: clause pass@1 136/168 (81.0%) is above Python's 75% and
above this run's Python 130/168 (77.4%); solved within the cap is 165/168
(98.2%) against 153/168 (91.1%). Clause's mean turns to green fell from 1.82
to 1.25.

Read the head-to-head with the confound stated: Python's total is dragged down
by `nemotron-3-ultra` collapsing on Python (9/24 solved, 0/24 pass@1; it was
14/24 in the previous run). Without that model, clause 120/144 (83.3%) vs
Python 130/144 (90.3%) — Python still ahead by ~7 points on the six-model
panel. Clause is ahead on pass@1 in 3 of 7 models (deepseek, mistral,
nemotron), behind in 4 (glm, kimi, gpt-oss, minimax). Frontier (HAS-SOP-001) is
the remaining gap: 6/21 vs 18/21.

The 32 remaining clause first-try misses: 5 no code block, 3 `E2006`
prelude-name redefinition, 3 `E3001` `List<T>` vs `Text`, 2 `D1004` brand
refinement, 2 `E1001` missing `;` at EOF, 2 `E2001` unknown name `author`,
2 `E2005` `Change` pattern missing `rollback`, 12 one-off syntax/type slips
(E1001, E3001, E3005); 0 decode-shape misses, 0 logic errors. The full
classification is in `research/agentic-programming-languages/FIRST-TRY-GAP.md`.
