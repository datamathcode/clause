# P3 — "a human approved" that is not oversight

## The pain

Human-in-the-loop is the default answer to high-risk AI, and the approval step
is the easy part. The judgment is not: reviewers only moderately agree on what is
risky (Fleiss' κ = 0.52 on 125 hand-labelled agent actions), and realized safety
is an **inverted-U** in escalation rate — past the reviewer's capacity, more
escalations make the system less safe because a malicious action buried in a
stream of benign ones gets rubber-stamped (E7). Meanwhile the compliance side
wants exactly the opposite of a click: under Art. 14 of the EU AI Act a denial's
trace must contain `oversight.reviewed = true` **and a reviewer identity** (E6),
and SOC 2 evidence wants an `approval_ref` with the ticket, the approver, and the
gate's threshold at decision time (E9). Only 47% of surveyed organisations can
produce a complete evidence package on demand (E3).

Three different failures, one decision: *may this decision be finalized?*

## What the contract decides

Given a high-risk decision record — system, outcome, who decided, whether it was
reviewed, who reviewed, and how long after the decision — it decides whether the
decision may stand.

| clause | fires when | verdict |
|---|---|---|
| `review-required` | high-risk, no review recorded | needs_approval |
| `reviewer-missing` | "reviewed", but no reviewer is named | deny |
| `reviewer-not-qualified` | the reviewer is not on the system's assigned list | deny |
| `self-review` | the reviewer is the person who decided | deny |
| `review-stale` | the review came more than 24 hours after the decision | needs_approval |

Non-high-risk decisions pass without review — the duty is scoped, and pretending
everything is high-risk is how approval fatigue starts.

## Why `needs_approval` and not `deny` for a missing review

A decision with no review is not *wrong*; it is unfinished. `deny` would say the
decision may not be made, which is a different policy. `needs_approval` says a
person must look before it stands, and the clause names which of the two reasons
applies. That distinction is the reason the language has three verdicts rather
than two.

The same logic drives `review-stale`: a review recorded three days after the
decision did not oversee it, so the right outcome is a fresh review, not a
permanent refusal.

## What the verdict gives an auditor

- **who** reviewed — the seat is an input of the request, which the verdict pins
  by `request_sha256`; `Allow` is a unit variant and carries no `evidence` of its
  own, so the seat is read from the stored request beside the verdict,
- **why that person** (`reviewer-not-qualified` proves the list was checked),
- **independence** (`self-review` proves the check exists even when it passes),
- **timeliness** (`review_lag_minutes` is in the request, so the stored record
  carries the number the verdict was made on).

Together the verdict and the request it pins give the Art. 14 "reviewed = true
and a reviewer identity" (E6) plus the `approval_ref` fields (E9), with the rule
that fired named explicitly on the paths that deny or escalate. The
contract hash pins the list of qualified reviewers at the moment of the decision,
so a later change to who may review cannot be read back into an old record.

## What it does not do

- **It does not know whether the reviewer read the case.** κ = 0.52 is the
  measured ceiling on agreement about what is risky (E7); a contract can require
  a named, qualified, independent, contemporaneous review, and cannot make it a
  good one.
- **It does not see the model's reasoning.** The facts arrive at the boundary;
  if the decision record misstates the outcome, the contract decides the
  misstatement.
- **It does not enforce.** A verdict of `needs_approval` means the caller must
  hold the action, which is precisely the gate only 32% of organisations have made
  mandatory and automated (E3).
- **It does not replace an appeals process.** Art. 14 oversight is not the same
  as the affected person's right to contest a decision; that is a separate
  workflow this folder does not model.

## Run it

```sh
PYTHONPATH=src python3 -m clause.cli check \
  use-cases/human-oversight/contract.clause \
  use-cases/human-oversight/requests/deny-self-review.json
# exit 2, clause "self-review"
```

Seven fixtures cover the two allow paths, the two escalations, and the three
denials; `expected.json` is enforced by `tests/test_use_cases.py`.

## Sources

E3 (47% can produce an evidence package; 32% have a mandatory automated gate),
E6 (Art. 14: reviewed + reviewer identity; the prose/runtime gap), E7 (κ = 0.52;
the inverted-U; flooding), E8 (Art. 12/19/26 logging and the six-month floor),
E9 (`approval_ref` fields). See [`../EVIDENCE.md`](../EVIDENCE.md).
