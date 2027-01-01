# The contract to implement

Implement the Handoff half of HAS-SOP-001 as a program that answers one question
for a request: **allow** or **deny**. Name the program `has_sop_001_handoff`.

## Fixed contract data

Seats: `founder-ceo`, `ml-research`, `cody`, `default`, `lemma`

Handoff base fields — every handoff requires all five:

`artifact`, `check`, `owner`, `check_time`, `risk_class`

Handoffs:

| id  | from          | to        | extra fields |
|-----|---------------|-----------|--------------|
| H6  | `ml-research` | `default` | none         |
| H3  | `cody`        | `default` | `approval`   |

## Requests

A request is a JSON object whose `kind` is `"Handoff"`. In clause the request type
is an `enum Request` with that one variant: an enum is decoded from an object whose
`kind` names the variant, with the variant's fields beside it.

```json
{
  "kind": "Handoff",
  "handoff": "H6",
  "from": "ml-research",
  "to": "default",
  "fields": [
    {"name": "artifact", "value": "the contract draft"},
    {"name": "check", "value": "pytest"},
    {"name": "owner", "value": "ml-research"},
    {"name": "check_time", "value": "2026-12-28T05:00:00Z"},
    {"name": "risk_class", "value": "question"}
  ]
}
```

## Rules

1. the handoff id must be declared (H6 or H3); otherwise deny
2. `from` must be one of that handoff's senders; otherwise deny
3. `to` must be one of that handoff's receivers; otherwise deny
4. every handoff base field, and every extra field of that handoff, must appear in
   `fields` with a non-empty `value`; otherwise deny
5. otherwise allow

Name each rule you fire in the reason, so a denial says which of the four it was.

## What correct means

The program is graded by running it against request fixtures and comparing its
verdict with the expected one. A program that compiles but returns the wrong
verdict on any fixture is not correct. Write it in one fenced `clause` block.
