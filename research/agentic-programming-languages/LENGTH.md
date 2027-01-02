# The length question — is clause's source length why its first try fails?

**Status:** measured 2026-12-30. **Conclusion:** length is not the lever, and the
2.7× figure that motivated the question is mostly the artifact clause exists to
produce, not syntax noise.

The question came from the frontier gap: clause's reference decision procedure for
HAS-SOP-001 is 199 lines against 73 for the Python baseline, and its frontier
first-try misses are single-token slips in programs of **98–240 lines** — the
twelve code-bearing misses on `has-sop-001` in `results/suite-2026-12-29`, measured
from the stored `turn-1.txt` transcripts (three more of that task's misses had no
code at all).

## 1. The ratio is a frontier-task property, not a language property

Reference solutions across the eight eval tasks:

| task | clause | python | ratio |
|---|---|---|---|
| seat-gate | 18 | 15 | 1.20 |
| merge-gate | 17 | 13 | 1.31 |
| review-gate | 35 | 25 | 1.40 |
| deploy-window | 29 | 19 | 1.53 |
| ticket-router | 29 | 19 | 1.53 |
| spend-limit | 22 | 13 | 1.69 |
| approval-threshold | 38 | 22 | 1.73 |
| **has-sop-001** | **199** | **73** | **2.73** |
| total | 387 | 199 | 1.94 |

Median **1.5×**. Only the frontier task reaches 2.7×, and it is also the only task
whose reference is over 100 lines. "Clause is 2.7× as long" is therefore a
statement about one contract, not about the language.

## 2. Ceremony is not where the lines are

The 199-line frontier reference, by line kind:

| kind | lines | share |
|---|---|---|
| blank | 18 | 9% |
| brace / terminator only | 8 | 4% |
| declaration header | 21 | 11% |
| comment | 2 | 1% |
| logic | 150 | 75% |

The things a terser syntax could remove — braces, headers, blank lines — are
**24%** together, and half of that is whitespace a formatter owns anyway.

## 3. A quarter of the file is the evidence payload

In the frontier reference, `Reason {` is constructed **14 times**, with 14
`clause:`, 14 `text:` and 14 `evidence:` lines and 12 `Deny {` sites — roughly a
quarter of the file.

`eval/solution.py` returns bare verdict strings: 19 `return` statements and zero
reason objects.

So the comparison is not like for like. Clause's reference produces
`Deny { reasons: [Reason { clause, text, evidence }] }`; the Python baseline
produces `"deny"`. Give the Python arm the same payload and its length rises
towards clause's. The 2.7× is largely **the product**, not the papercut — the
verdict-as-proof-object gap (G1) is what occupies the extra lines.

## 4. What could still be cut, and what each costs

| change | lines saved | cost | verdict |
|---|---|---|---|
| optional trailing `;` | ~0 (a character per declaration) | grammar churn for nothing | reject |
| tighter `match` separators | ~0 (already optional after `}` arms) | — | reject |
| prelude helper for `deny(...)` | up to ~40 on the frontier | blocked: `Reason.clause` is `Text(pat: …)`, so a `Text` parameter cannot construct it — only a literal can; would require weakening T8/T9 | reject |
| compact `deny("clause", …)` form | up to ~40 | a second way to write an existing construct, against one canonical form (§5.1) | reject |
| make `evidence` optional | ~14 | removes the requirement to show what the decision rested on — deletes part of G1 | reject without a CEO decision |

## 5. What this changes

- **No grammar change.** The measured saving (10–15% of source, at best) does not
  buy back the properties the length is spent on: exhaustive matching, nominal
  types, and a deny that must name its clause and its evidence.
- The frontier gap is not one number: quote the per-model table in
  `eval/RESULTS.md` rather than a summary of it. In the recorded `suite-2026-12-29`
  reading, clause is ahead on pass@1 in 3 of 7 models and behind in 4; excluding
  nemotron, whose Python arm collapses, it is 120/144 against 130/144. The 32k
  re-measurement and its per-model table are in review, not on `main`.
- "Long programs slip" is currently a **one-task observation**: the frontier is
  the only task at that size, so it cannot be separated from task difficulty yet.
  If that is to be tested properly, the suite needs a second large contract — not
  a shorter grammar.

## 6. If length is attacked later

Attack the interface, not the grammar: let an agent build the contract in stages
with the checker between them (write the request types, check, add one clause,
check), and measure turns and tokens with the existing suite. That is a change to
how contracts are authored, which is where the cost actually is; it does not
require making the language less checkable.

## 7. Revision, 2026-12-31 — the effect is real, the remedy analysis stands

Section 1 measured *where* the lines are, and section 5 concluded from that
"length is not the lever". That conclusion was about the **remedy**: ceremony is
24% of the file, so no syntax diet can close a 2.7× gap that is mostly the
evidence payload. It was never a claim that length is free.

Two more contracts now measure what length costs. Seven models, three trials per
cell, three sizes:

| contract | clause lines | clause pass@1 | python pass@1 |
|---|---|---|---|
| `retention-gate` | 98 | 17/21 (81%) | 18/21 (86%) |
| `release-gate` | 183 | 12/21 (57%) | 17/21 (81%) |
| `has-sop-001` | 199 | 11/21 (52%) | 18/21 (86%) |

Clause falls with size — 81 → 57 → 52 — while the Python baseline is flat at
81–86%. Excluding `gpt-oss`, which fails at every size for reasons that are not
length, clause reads 17/18 (94%) → 12/18 (67%) → 11/18 (61%) against 15/18 → 14/18
→ 15/18. `glm-5.3` tracks size exactly: 3/3, 1/3, 0/3.

So, revised: **length costs clause first-try success, and it costs Python
nothing** — but the note's remedy analysis is unchanged, because the lines are
still 24% ceremony and a quarter evidence payload. The lever is the interface —
build the contract in stages with the checker between them — and that is now
testable against this curve rather than against a hunch.

Caveat, stated because section 6.5 of `eval/RESULTS.md` demands it: 21 trials per
cell gives intervals roughly ±15 points, so the *shape* (three sizes, one arm
falling, the other flat, `glm` monotone) carries the claim, not any single pair of
numbers.

## Change log

- 2026-12-30 — note created: per-task ratios, the ceremony breakdown, the
  evidence-payload finding, and five options with their costs.


- 2026-12-30 — note created: per-task ratios, the ceremony breakdown, the
  evidence-payload finding, and five options with their costs.
