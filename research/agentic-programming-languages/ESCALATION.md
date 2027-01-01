# Can the escalation payload be contract-defined?

**Question.** `NeedsApproval` should tell a host *who* must approve and *what to
show them*. Should that live in the prelude, or can a contract declare it itself?

**Answer as built (2026-12-31):** a contract can *declare* the payload and can
*construct* it, but it cannot *carry* it across the boundary. The prelude decides
that shape, and today that shape is a string.

## What was built

`use-cases/spend-approval/` — P4, the deferred "an agent moves money" case — with
its own `record Escalation { approver: SeatId, summary: Text, cap: Int }`. The
contract constructs an `Escalation` and then has nowhere typed to put it:

```clause
let who: SeatId = SeatId("founder-ceo");
let why: Text = "a spend above the small limit needs one approver";
NeedsApproval { reason: Reason {
  clause: "spend-approval",
  text: "above the small limit; the Founder and CEO must approve",
  evidence: ["approver={who}", "summary={why}"],
} }
```

The verdict a consumer receives:

```json
{"verdict": "needs_approval",
 "reasons": [{"clause": "spend-approval",
              "evidence": ["approver=founder-ceo",
                           "summary=a spend above the small limit needs one approver"]}],
 "proof": {"contract_sha256": "...", "request_sha256": "..."}}
```

The `Escalation` record did not survive the boundary. Its fields became two
strings in `evidence: List<Text>`, and a host that wants the approver must parse
`"approver="` out of a text field — which the spec explicitly says is not the API
("diagnostic `id` and structured fields are the API; `text` is not", §8 R2, applied
to verdicts by the same reasoning).

So the cheap version works, and its limitation is precise: **typed inside the
contract, string outside it**.

## Why the language cannot do better today

Three facts, each checkable in the prelude:

1. `NeedsApproval { reason: Reason }` — one field, no more.
2. `Reason { clause, text, evidence }` — `evidence` is `List<Text>`, the only
   variable-length channel.
3. `decide` is the only exported rule, and it must return `Verdict`; a contract
   cannot add a second entry point to hand its escalation record over.

## An incidental defect found on the way

`opaque type Currency = Text(pat: "^[A-Z]{3}$")` fails with **`E1003`,
"interpolation is not allowed in a type literal"** — the `{3}` quantifier is read as
an interpolation. Regex quantifiers therefore cannot be written in a pattern, and
the contract had to spell it `"^[A-Z][A-Z][A-Z]$"`. Either patterns should not
interpolate, or the diagnostic should name the quantifier case; today an author
gets a message about interpolation that has nothing to do with what they wrote.

## Options

| option | cost | verdict |
|---|---|---|
| leave it string-encoded, documented | none | **current** — honest, and matches the boundary: Clause decides, the host acts |
| add a typed field to `NeedsApproval` | breaking prelude change: every contract, example and fixture needs the field; `lang` bump plus `clause migrate` | defer until something needs the payload machine-readable |
| make `evidence` polymorphic | breaks the one list type the prelude has, and `List<T>` has no union to put there | reject |

## Recommendation

Keep the contract-defined version. It is sufficient for the product this language
is: the verdict names the clause, the evidence, and the approver *as the contract
chose to name them*, and the proof pins the contract and request hashes so the
decision can be re-checked later. If a machine-readable escalation ever becomes a
requirement, that is a deliberate `lang` bump — a versioned decision — rather than
a drift made quietly in a use case.

## Change log

- 2026-12-31 — built P4, measured what crosses the boundary, found the `{n}`
  pattern defect, recorded the three options.
