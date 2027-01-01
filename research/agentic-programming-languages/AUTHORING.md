# Agent authoring of decision contracts: what we measured

*2026-12-31 — the record of one day's measurement programme on `clause`. Written to be
read by someone deciding whether to invest in this, not to sell it.*

## The question

`clause` exists on a claim: an agent can write a contract that decides, and the
artefact proves what it decided. The second half of that claim is engineering — a
total checker, typed verdicts, a proof object that pins the contract and the request.
The first half is empirical and had never been measured: **can an agent actually write
one, first try, from the reference alone?**

Everything below is an attempt to answer that with numbers, including the parts where
the answer was unflattering.

## Method

Tasks are natural-language specs with fixture requests and expected verdicts, graded
by running the produced program against the fixtures. The headline metric is
**pass@1**: the program is correct on every fixture, written in one turn, with no
compiler feedback — the strictest and most honest reading of "an agent writes it".

Seven models, one provider, twenty one-turn trials per model per task, Wilson 95%
intervals throughout. Model identity is fingerprinted (`eval/models.json`: manifest
digest, `modified_at`, parameters, quantisation) because a cloud model name is not a
checksum. The repo's own rule, adopted today: **a headline cell is twenty trials or it
ships with its interval and no verdict.**

## What we found

**1. Authoring is a gradient, not a wall, and the Python gap is real.** On a 199-line
contract: deepseek 19/20 (95%), kimi 16/20 (80%), mistral 14/20 (70%), glm 11/20 (55%),
minimax 9/20 (45%), nemotron 4/20 (20%), gpt-oss 0/20 (0%) — aggregate 73/140, **52%
[44–60]**. The Python arm writes the same contract at **83% [69–92]**. So the language
gap is roughly thirty points of first-try success at this size, concentrated in the
lower half of the model distribution.

**2. Length is the dominant lever, and it is causal.** Halving the same contract
(same domain, same rules, sliced to one variant, 199 → 86 lines) raised the aggregate
from **52% to 69% [60–76]**. The confound — fewer lines or fewer ideas — was then
separated: the same four rules with a spec demanding a fuller evidence payload, which
models dutifully produced (+24 median lines), dropped the aggregate to **46% [38–55]**
with the rule count held fixed. Verbosity costs; brevity pays. This is the only
intervention in the programme that moved the aggregate with non-overlapping intervals.

**3. Decomposition multiplies, so it is a tool for strong models only.** Split into
its three rule sets and graded jointly, the same contract is worth 40% aggregate
against 52% as one artefact. Per model the split is decisive in both directions:
minimax 45% → 81%, mistral 70% → 81%, but glm 55% → 18%. Three contracts at p each
multiply; a single weak piece destroys the deployment. Stated as guidance: *decompose
when each piece is near-certain*, never *decompose*.

**4. Diagnostics carry the repair loop; the transport is worthless.** Seeded-defect
work showed the loop rescuing mid-tier models (glm 4/9 → 9/9, nemotron 2/9 → 8/9). The
protocol question — ask for a unified diff or the whole program? — was then tested
properly, paired from identical starting programs: **7/14 repaired either way, median
difference 14 tokens**. The saving seen on injected single-token defects (−59%) does
not transfer to real failures, because a real failure needs a multi-line edit and the
diff grows to the size of the rewrite. Ship the simple protocol; spend nothing here.

**5. Prompt-side interventions do not replicate.** A compact-output instruction
looked like a 1/5 → 4/5 win on one model and reversed on replication (16/35 → 14/35,
with a 5/5 → 1/5 regression). Adding six accurate anti-patterns to the reference
eliminated four classes of syntax error in the transcripts — `;`, `/* */`, `?`, tuples
all went to zero — and changed no score at all. The model reallocated its slips rather
than reducing them.

**6. The floor is a capability wall, not a documentation problem.** `gpt-oss` scores 0
at 98, 183 and 199 lines, under both request encodings, at two token budgets, with and
without the extra guidance. Across eighty failures there is not one brand-related
diagnostic; the slips are Python-ish idioms (`name = value`), missing declaration
separators, `let` outside a block, tuples. Teaching four of the ~17 slip classes
changes which slip happens, not whether one does.

## What we withdrew

A day of measurement is mostly a record of things that stopped being true. Withdrawn
explicitly, in `eval/RESULTS.md` where the numbers live:

- **"Three of seven models are at parity with Python."** An artefact of three-trial
  cells. At twenty trials only one model is near the Python arm's level.
- **The compact instruction as a lever.** It does not replicate.
- **The −59% diff-repair saving.** It is a ceiling from one-token defects, not an
  expectation on real failures.
- **Brand construction as the floor.** Refuted by the transcripts; the failures are
  idiom slips.
- **Any per-model sentence built on three trials.** The same code scored 13/21 and
  10/21 on consecutive runs.

## What follows

For anyone using `clause` with agents today: keep contracts **under ~100 lines**, one
request kind each, and let the host combine them — accepting that combination
multiplies failure, so this pays only when every piece is reliable. Expect strong
models to be at parity with Python at that size and weaker ones not to be at any size.

For the language: the measured gap points at **composition**, not at syntax. The
surface has ~17 ways to slip and teaching them changes nothing; what the data says is
missing is a way to express "these small contracts are one decision" without the host
doing it and without multiplying failures silently. That is a spec-level question, and
it is the only lever here with evidence behind it.

For the measurement itself: twenty trials or an interval; a manipulation check before
believing any prompt intervention; paired designs when comparing protocols; recorded
model fingerprints. Three of the four findings above that failed were caught by those
rules after they had already been reported as wins.

## Limitations

Seven models from one provider over one afternoon; one domain family (an SOP handoff /
change / review contract); `pass@1` as the metric, which understates what a deployment
with repair achieves; cloud manifests that may not track the served weights; and a
task set authored by the same person who wrote the language. The numbers describe this
language and these models, not "agentic programming languages" as a class.
