# Contract composition: what the measurements say is missing

*A design note, not a spec. It states the problem, separates two questions that are
easy to confuse, and lists what has to be decided before a `lang` bump.*

## The measurement that motivates this

`clause` gives an agent one unit of work: a single file exporting one rule,
`decide(req: T): Verdict`. That unit has a measured size limit.

On the 199-line frontier contract, seven models, twenty one-turn trials a model,
first-try success is 52% aggregate against a Python arm's 81–86%. Slice the same
contract into its three rule sets and the pieces are individually far easier —
`minimax` goes 45% → 81%, `mistral` 70% → 81% when each piece is graded on its own.
But a deployment that needs all three pieces to be right succeeds at the **product**:

| | aggregate |
|---|---|
| one 199-line contract | **52%** |
| three contracts, graded jointly | **40%** |
| three contracts at n=20 each, per model | wins for strong models, collapses for weak ones |

That is the whole tension. Small units are easier to author; combining small units
multiplies their failure. Today the combination happens **outside the language**, in
whatever host calls the contracts — which is where the second problem starts.

## Two problems, only one of which composition can fix

**Problem A — authoring multiplication.** Three pieces at 0.9 each give 0.73 jointly.
Composition does not change this arithmetic: the pieces are still authored separately
and each still has a failure rate. Anything that claims an authoring benefit from
composition has to show it, and nothing in our data suggests it will.

**Problem B — integration, currently untested and outside the trust boundary.** With
the host combining contracts, four things are true and none is checked by the tool:

1. **The router is glue.** The host decides which request goes to which contract. A
   request variant nobody routes is silently unhandled, or worse, handed to a contract
   that says `Allow` because it never considered that shape.
2. **Shared types can diverge.** `SeatId` is declared in each contract. If one is
   `^[a-z][a-z0-9-]*$` and another widened by a character, both compile and the pair is
   inconsistent.
3. **There is no "not mine".** `Verdict` is `Allow | Deny | NeedsApproval`. A contract
   handed a request it does not understand has no honest answer, so the router must be
   right rather than defensive.
4. **The proof is per-contract.** `contract_sha256` pins one file. A composite decision
   is pinned by nothing: a witness recording it cannot say which set of contracts the
   decision came from, or prove the set was the intended one.

Problem B is what a language can fix, and it is a real gap: it is the difference
between "three contracts that happen to be deployed together" and "one decision".

## The smallest primitive that fixes B

A **bundle**: a file that names the contracts and maps request variants onto them.

```clause
lang 3
bundle has_sop_bundle

shared sop/shared.clause            // SeatId, HandoffId, RiskId declared once
use Handoff => contracts/handoff.clause
use Change  => contracts/change.clause
use Review  => contracts/review.clause
```

What the checker would have to prove — these are the design questions, not
implementation details:

1. **Totality of dispatch.** Every variant of the request enum is handled exactly
   once. A variant with no handler is an error; a variant with two is an error. This
   is the same exhaustiveness rule the language already applies to `match`, lifted to
   the file level.
2. **Type agreement.** The shared declarations are single-sourced: each contract's
   request type must come from `shared`, and a bundle whose contracts disagree about a
   shared type does not check. This kills problem 2 outright.
3. **One proof.** The bundle emits `verdict/v1` with a `bundle_sha256` covering every
   member contract plus the dispatch table, so the composite decision is pinnable the
   same way a single one is. That is what makes it usable by a witness.
4. **Composition is not evaluation-order dependent.** Each request matches exactly one
   variant, so exactly one member evaluates. No merging of verdicts, no precedence
   rules, no "most restrictive wins" — that would be a policy engine, which this
   language is not.

That last point is the constraint that keeps composition inside the language's
identity: a bundle is a **router with a proof**, not a policy algebra.

## What must be decided before writing the spec

1. **Does `shared` need to be a file, or can types be referenced across members by
   name?** Single-sourcing needs a resolution order and a cycle rule.
2. **Is the bundle the entry point, or a wrapper around an existing contract?** If a
   bundle is the entry point, `clause check` on a bundle must decode a request whose
   `kind` selects the variant, which is the same decode rule the enum already has.
3. **What does the proof name?** `bundle_sha256` over a canonical ordering of members,
   and whether each member's own `contract_sha256` appears in the proof so a verifier
   can check the parts independently.
4. **Does this need `lang 3`, or can it be a new file class under `lang 2`?** It adds
   syntax (a `bundle` declaration), so by the repo's own rule it is a `lang` bump with
   a migration note.
5. **What happens to the CLI?** `clause check bundle.clause request.json` — and whether
   `clause reference` must grow a section describing bundles.

## What would falsify this

The note is only worth writing if the claim is testable. Three things would show
composition is the wrong lever:

- **Integration already works.** If a host-composed deployment of the three pieces
  produces the same verdicts as an equivalent single contract on every fixture, the
  glue risk is theoretical and the primitive is ceremony. This is measurable today,
  without any language change, by writing the router as a script and grading it.
- **Authors cannot write bundles reliably.** If an agent's first-try rate on a bundle
  is not near its first-try rate on a trivial file — and it should be trivial, since a
  bundle has no logic — the primitive has its own authoring cost.
- **The product dominates anyway.** If deployments are always as brittle as the piece
  product, composition buys auditability and nothing operational, which is still worth
  having but changes the pitch: it would be a *proof* feature, not an *authoring* one.

The first of those is the cheapest and decides whether the rest is worth doing.


## The second test: can a model author a bundle in one shot?

The first test showed a hand-written router reproduces the monolith exactly (25/25), so
integration is not where composition earns its place. The remaining question was whether
*writing* three contracts together is easier than writing one big one — the one authoring
claim a bundle could make.

One prompt, the full spec, an instruction to reply with three complete contracts, graded
jointly on all 25 fixtures. Twenty trials a model:

| model | bundle joint | monolith | product of its own pieces |
|---|---|---|---|
| deepseek-v4.1-flash | **20/20** | 19/20 | 1.00 |
| glm-5.3 | 5/20 | 11/20 | 0.05 |
| nemotron-3-ultra | 6/20 | 4/20 | 0.18 |
| gpt-oss:120b | 0/20 | 0/20 | 0.00 |
| aggregate | 31/80 (39%) | 34/80 (42%) | — |

**No authoring benefit.** The bundle lands where the monolith lands, intervals overlapping.
The reason is visible in the output size: the monolith is 199 lines, and the bundle replies run
140–202 lines (medians: deepseek 182, nemotron 146, glm 140, gpt-oss 202). Writing them separately is what makes pieces easy; writing them together is the same
job as writing the monolith with different punctuation.

**And the product rule overstates the penalty.** Authored separately, glm's three pieces
scored 40%, 25% and 45% — handoff in `length-control-20-2026-12-31`, change and review in
`decomposition-20-2026-12-31`, 20 trials each — a product of 0.045, about 0.05 — yet the joint
came out at 0.25 (5/20). The failures are correlated: in 11 of glm's 15 failed trials the
Change and Review programs, the two that need the `[approval]` effect, carry the same `E3013`
(`NeedsApproval` without the effect), while Handoff passes all 8 fixtures in 10 of the 15.
Joint tracks the weakest piece (25%), not its cube. That corrects the guidance in
`AUTHORING.md`: the geometric-mean rule describes pieces authored *separately*, and is too
pessimistic for a deployment authored in one sitting.

**The failure classes are the monolith's**, not new ones: missing effect, literal-as-pattern,
expected-type-found-`(`. Bundling adds no way to slip.

## Status — both falsification tests are done, and neither supports a primitive

`eval/router.py` is the host glue, written the way a deployment would write it: dispatch
on `kind`, run that contract, return its verdict. Graded against the monolith's own 25
fixtures:

**25/25 agree.** Every verdict the 199-line contract produces, the three-contract
deployment with a hand-written router reproduces exactly. On this contract, integration
costs nothing functionally.

The fail-closed property is better than feared. A request whose `kind` no contract
declares — `"Escalate"`, say — is rejected by each piece with **`D1005` (unknown
variant)**, not silently allowed. A mis-routed request cannot come back as `Allow`; it
comes back as a diagnostic. That removes the failure mode I was most worried about.

What is left is narrower than the proposal above assumed:

- **Problem A (authoring multiplication) is untouched** — composition cannot reach it.
- **Problem B (integration) is real but not functional.** The router reproduces the
  monolith exactly; what is missing is not behaviour but *evidence*: nothing proves the
  dispatch is total, nothing pins the member set, and nothing stops a host from turning
  `D1005` into whatever it likes.

So the honest conclusion is that a bundle primitive would be an **audit feature, not a
correctness fix**, and a `lang` bump is a high price for that. It becomes worth doing
when something needs the composite proof — which is precisely the decision-bound witness
in `datamathcode/agent-guarantees`, and not before.

Recommendation: **do not propose `lang 3` now.** The second test removed the last authoring
argument for it: a bundle is no easier to author than the monolith, and the only thing it would
add is proof structure. Keep `eval/router.py` as the reference
glue and the falsification test, and revisit composition when the witness needs to record
a decision that came from more than one contract. Until then the authoring advice stands
unchanged: contracts under ~100 lines, one request kind each, combined by the host.
