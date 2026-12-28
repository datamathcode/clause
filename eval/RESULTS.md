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
