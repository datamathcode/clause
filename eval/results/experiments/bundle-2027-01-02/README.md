# bundle-2027-01-02 — can a model author a decomposed deployment in one shot?

One prompt: the full `has-sop-001` spec plus an instruction to reply with three complete
contracts, one per request kind, in a fixed order. Graded jointly against the monolith's 25
fixtures (`kind` stripped, routed to the program for that kind). A trial passes only if all
three programs are right.

20 trials per model, temperature 0.2, max_tokens 32000, 2027-01-02.

| model | joint | handoff | change | review | monolith pass@1 | product of the observed pieces |
|---|---|---|---|---|---|---|
| deepseek-v4.1-flash | **20/20** | 160/160 | 180/180 | 160/160 | 19/20 | 1.00 |
| glm-5.3 | 5/20 | 120/160 | 45/180 | 40/160 | 11/20 | 0.05 |
| nemotron-3-ultra | 6/20 | 70/160 | 105/180 | 112/160 | 4/20 | 0.18 |
| gpt-oss:120b | 0/20 | 14/160 | 0/180 | 80/160 | 0/20 | 0.00 |
| **aggregate** | **31/80 (39%, CI 29–50)** | | | | **34/80 (42%)** | |

## What it shows

1. **No authoring benefit.** 39% against the monolith's 42% — intervals overlap, no difference.
   Writing three contracts in one reply inherits the difficulty of the whole spec, which is what
   the length work predicted: the monolith is 199 lines, the bundle reply is ~186.
2. **The product rule overstates the penalty.** glm's pieces scored 25%, 5% and 5% separately;
   their product predicts 0.05 joint, and it scored 0.25. The pieces written in one reply fail
   *together*: glm's failed trial carries the same `E3013` (missing `[approval]` effect) in all
   three programs. One misunderstanding, three failures — so joint ≈ single-piece rate, not its cube.
3. **The failure classes are the monolith's**, not new ones: `E3013` missing effect, `E1001`
   literal-as-pattern, `E1001` expected-type-found-`(`. Nothing about bundling adds a way to slip.

## Notes on this run

`results.jsonl` was overwritten by each model's process (the driver rewrote one shared file per
model). The per-trial records were recovered from the process log and are in
`results-recovered.jsonl`; `results-positional-extractor.jsonl` is the discarded first run whose
grader crashed on a two-block reply. `replies/` holds every raw reply.
