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


### The geometric-mean rule holds for pieces authored separately

A bundle — the whole spec, one reply, three contracts — scores 31/80 (39%) against the
monolith's 34/80 (42%), intervals overlapping. So decomposition is not an authoring lever in
either form: pieces authored in separate sittings are easy and multiply; pieces authored in one
reply inherit the monolith's difficulty.

The multiplier itself is too pessimistic when the pieces share an author context. glm's three
pieces scored 40%, 25% and 45% separately (handoff in `length-control-20-2026-12-31`, change
and review in `decomposition-20-2026-12-31`, 20 trials each) — a product of 0.045, about 0.05 —
but scored 0.25 written together (5/20). In 11 of its 15 failed trials the Change and Review
programs, the two that need the `[approval]` effect, carry the same `E3013`, while Handoff
passes 8/8 in 10 of the 15: the failures are correlated, not independent. Use the product for
pieces authored apart; expect joint ≈ the weakest piece when they are authored in one sitting.


### Lines are not the lever; precise obligations are

A direct test: the same task, the same fixtures, one arm told to write the contract in 55 lines
or fewer (one-line records, no comments, one short reason per denial, no evidence lists, with an
explicit warning not to drop a check). Twenty trials a model.

| model | as written | terse |
|---|---|---|
| deepseek-v4.1-flash | 20/20 | 20/20 |
| glm-5.3 | 14/20 | 2/20 |
| nemotron-3-ultra | 5/20 | 9/20 |
| gpt-oss:120b | 0/20 | 0/20 |
| aggregate | 39/80 (49%) | 31/80 (39%) |

Output halved — mean 84 to 41 lines — and the score fell. So the 86-line (69%) versus 126-line
verbose (46%) gap was never about formatting: the verbose task requires more *concepts*, and
this experiment held the concepts fixed while cutting the lines.

The split is the finding. deepseek wrote 30-line contracts and still scored 20/20, which proves a
correct compact contract exists. glm fell to 2/20 with 18 trials that did not compile at all —
missing `;` before `rule`, `let` outside a block, and a refined field written as plain `Text`:
brevity spent precision. nemotron gained (5 → 9) because its verbose programs were breaking on
their own bulk.

What this rules out is instructing terseness. What it points at is the number of precise
obligations a decision carries — each rule, refinement and terminator a place to be almost
right — and the cheapest thing to do about that is not a smaller surface but a checker that
names the missed obligation, which is why repair converts 79% first-try into 93% solved.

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

## Why the verdict object matters, now

Everything here measures a producer with no reader. Authoring a contract is worth
something only if the decision it emits is consumed, and the consumer that makes the
verdict worth pinning is a **decision-bound witness**: a layer outside the model that
records what an agent did, bound to the deterministic decision artifacts it acted
under, so completeness can be proved rather than reported.

That layer is being built separately, in
[`datamathcode/agent-guarantees`](https://github.com/datamathcode/agent-guarantees),
which takes clause's `verdict/v1` shape as its first wire format — the rule that fired,
the evidence, and the contract and request hashes. It is deliberately not an enforcer:
it records and proves, and it never blocks. That is the same line this repo holds, and
the reason the two projects are separate.

Two consequences for this document. First, the `proof` object is not decoration; it is
the join key between a decision and an action, and `contract_sha256` plus
`request_sha256` are what let a third party re-check a decision months later. Second,
the measurement above should be read as an authoring result for a contract that
*someone else consumes* — which is also why `pass@1` and `solved` are reported
separately: the first is what a witness needs, the second is what a repair loop
supplies.

## Limitations

Seven models from one provider over one afternoon; one domain family (an SOP handoff /
change / review contract); `pass@1` as the metric, which understates what a deployment
with repair achieves; and cloud manifests that may not track the served weights. The
numbers describe this language and these models, not "agentic programming languages" as
a class.

One bias was tested rather than merely conceded: the task set was written by the person
who wrote the language, and the frontier spec named the exact shape of the request type.
Removing that sentence costs 5 points of aggregate first-try success (42.5% → 36.3% over
eighty trials) — the right direction, no significance, and largest on the two mid-tier
models. The hint is therefore **not** what the headline numbers rest on, which is worth
knowing and cannot be shown more strongly at this sample size.
