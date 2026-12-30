# The four gaps: claim register

The December-2026 survey of the agentic-programming-language class
([`REPORT.md`](REPORT.md) §6) found four capabilities that no language in it
ships. `clause` exists to fill them. This file is the register: each gap states
the claim, what the class lacks, what `clause` ships, **how the claim is measured
and what the number currently is**, and what would falsify it.

A filled gap is not the same as an effective one. Where a claim has no
measurement yet, that is stated plainly rather than implied.

| # | gap | status | effectiveness measured? |
|---|---|---|---|
| G1 | A verdict as a proof object | implemented | **no** — no drift experiment yet |
| G2 | A defect-detection score | published | **yes**, and the number is unflattering: 3/16 by the checker alone |
| G3 | Self-description in the decision's own vocabulary | half | **no** — the untested half is the claim |
| G4 | Evidence under perturbation | open | **no** — no instrument exists |

---

## G1 — A verdict as a proof object

**Claim.** A decision is an artifact, not a status line: it names the rule that
fired, the evidence it used, and the contract and request it was decided
against, so that a later reader can re-check it instead of trusting it.

**What the class lacks.** Every entry in the catalogue checks *code* and reports
whether the program is acceptable. None produces a decision artifact
([REPORT §6](REPORT.md), [unverified]).

**What clause ships.** `verdict/v1`:

```json
{"verdict": "deny",
 "reasons": [{"clause": "handoff-from", "text": "…", "evidence": ["…"]}],
 "proof": {"contract": "has_sop_001", "lang": 1,
           "contract_sha256": "…", "request_sha256": "…", "checker": "0.1.0"}}
```

`reasons` is non-empty by refinement for `Deny` (`List<Reason>(nonempty)`), so
"a deny must name a clause" is a compile error, not a convention. One canonical
printed form (`clause fmt`) makes the hashes formatting-stable, and T5 forbids
the clock, so the same contract + request produce a byte-identical verdict on
every seat.

**How effectiveness is measured** (not yet built): a *drift experiment*. Take a
verdict, change one byte of the contract or of the request, re-check, and confirm
the hash and the verdict change; take two semantically identical contracts,
format both to canonical form, and confirm they hash the same. Without this, "the
proof block lets an auditor detect drift" is an assertion about hashes, not a
measurement.

**What would falsify it.** A semantically neutral reformat changes
`contract_sha256`; or a semantically meaningful edit leaves it unchanged; or a
verdict cannot be reproduced from its own proof block.

---

## G2 — A defect-detection score

**Claim.** Publish how many injected semantic defects the checker rejects
*before any test runs*, so an agent-language claim can be judged on mutation
detection rather than on solved rates.

**What the class lacks.** The field publishes solved-rate benchmarks, both
author-run and saturated; no entry reviewed publishes a mutation or
defect-detection number ([REPORT §6](REPORT.md), [unverified]).

**What clause ships.** `eval/defects.py` — 16 injected semantic defects applied
to the reference contract and to the Python baseline in the same classes
(structural, behavioural, weakened refinement) — with results in
[`eval/RESULTS.md`](../eval/RESULTS.md) and `eval/results/defects.md`.

**The published number.**

| class | n | clause checker (no fixtures) | clause + fixtures | python + fixtures |
|---|---|---|---|---|
| structural (type, exhaustiveness, field) | 3 | **3 rejected** | 3 | 0 |
| behavioural (dropped rule, flipped comparison) | 12 | 0 | 12 | 12 |
| weakened contract (refinement dropped) | 1 | 0 | **0** | **0** |

**Why this is effectiveness, not just publication.** The score says plainly
where the claim is weak: the checker earns its keep on *structural* defects (a
renamed field, a removed match arm, a changed field type are rejected before a
fixture runs, and Python has no equivalent), but behavioural defects are the
fixtures' job in both arms, and one defect — dropping the `pat` refinement from a
brand — is caught by nothing. That last result is what makes `clause diff` a
requirement rather than a nicety.

**Where the claim is still thin.** 16 defects, one contract, coarse classes. A
score of 3/16 is a fact about this suite, not a property of the language.

**What would falsify it.** A defect class the checker is documented to catch that
it misses; or a defect attributed to the checker that the fixtures actually
caught.

---

## G3 — Self-description in the decision's own vocabulary

**Claim.** An agent can enumerate the language from the compiler itself, and the
identifiers in a decision are the contract's own clause identifiers rather than a
compiler's private numbering.

**What the class lacks.** Registries an agent can enumerate exist
(`vera errors`, `zero explain`). None is a *contract* language whose diagnostic
ids are the contract's own clause identifiers ([REPORT §6](REPORT.md),
[unverified]).

**What clause ships (half).**

- `clause reference --json` (`reference/v1`, ~4.3 KB), `clause errors --json`
  (`errors/v1`), `clause holes --json` — emitted from the compiler, drift-tested
  against the codes and builtins the checker actually uses, and budget-gated so
  the whole language fits a prompt.
- A decision's reasons *do* speak the contract's vocabulary: `Reason.clause` is
  a per-contract slug (`^[a-z][a-z0-9-]*$`, e.g. `handoff-from`).

**What is missing.** Compile diagnostics remain language-level `E`/`D`/`W` codes.
Nothing ties `E2041` to the contract clause or rule it endangers, so the second
half of the gap — the ids in a *decision* and the ids in a *diagnostic* sharing
one vocabulary — is not delivered.

**How effectiveness would be measured.** Either (a) ship the mapping (a diagnostic
that names the contract clause it affects) and show it, or (b) measure whether
agents need it: repair turns with and without the mapping, on the authoring eval.
Today the authoring eval measures diagnosis quality generally, not this claim.

**What would falsify it.** Agents repair no faster with the contract-vocabulary
mapping, or the mapping cannot be defined without ambiguity.

---

## G4 — Evidence under perturbation

**Claim.** A verdict survives edits that do not change meaning, and every edit
that does change meaning is visible — so an agent that maintains a contract over
time cannot silently invalidate an approval that was granted against it.

**What the class lacks.** Only the policy-logic line measures robustness to
input perturbation, and nothing measures whether an agent that edits a contract
keeps previously proven verdicts ([REPORT §6](REPORT.md), [unverified]).

**What clause ships.** Nothing yet. The building blocks exist — `clause fmt`
(canonical form), `clause diff` (semantic diff by canonical form), and the
`proof` block that pins a verdict to a contract hash — but no benchmark
exercises them on edits.

**How effectiveness will be measured** (`eval/perturb.py`, to be built). Two
edit families applied to a proven contract + fixtures:

- **neutral edits** (rename a binding, reorder match arms, add a comment): the
  semantic diff must report *no* change, and every previously proven verdict must
  be unchanged.
- **meaningful edits** (loosen or drop a refinement, raise a threshold, drop a
  rule, flip a comparison): the diff must report the change, and the verdicts
  that depend on it must move. A meaningful edit that moves no verdict *and* is
  invisible to the diff is a **silent change** — the failure this gap is about.

Reported metrics: diff recall on meaningful edits, diff precision on neutral
edits, verdict preservation on neutral edits, and the silent-change count. The
Python arm has no semantic diff, so its recall is 0 by construction; the fixture
suite is the only detector, and the number says how much that costs.

**What would falsify it.** Neutral edits produce diffs or move verdicts; or a
meaningful edit is neither diffed nor caught by any fixture.

---

## Priority

Ordered by how much of the claim is unproven, not by how easy each is:

1. **G4 — evidence under perturbation.** Fully open, the only gap where clause
   ships nothing, and it is the *maintenance* half of G1: a proof object that
   cannot survive an edit is a snapshot, not evidence.
2. **G1 effectiveness — the drift experiment.** Cheap, and G4 depends on the
   same primitives (hash stability, semantic diff). Until it runs, "the proof
   block detects drift" is untested.
3. **G3 second half — the contract-vocabulary mapping.** Needs a language
   decision (what a diagnostic names) and an eval to show it helps.
4. **G2 scale — a wider defect suite.** More contracts and defect classes; the
   current 3/16 is a suite fact, not a language property.

The question that sits under all four — whether clause's longer source is why its
first try fails — is measured separately in [`LENGTH.md`](LENGTH.md): the ratio
is 1.5× on ordinary tasks, the frontier's 2.7× is mostly the evidence payload
itself, and no grammar change buys back more than the properties it would cost.

## Change log

- 2026-12-30 — register created. G1 and G2 restated with their evidence; G3
  recorded as half; G4 recorded as open; priority set (G4, G1-effectiveness, G3,
  G2).
