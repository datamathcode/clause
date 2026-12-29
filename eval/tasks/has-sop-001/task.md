# The contract to implement

Implement HAS-SOP-001 as a program that answers one question for a request:
**allow**, **needs_approval** or **deny**. Name the program `has_sop_001`.

## Fixed contract data

Seats: `founder-ceo`, `ml-research`, `cody`, `default`, `lemma`

Handoff base fields — every handoff requires all five:

`artifact`, `check`, `owner`, `check_time`, `risk_class`

Handoffs:

| id  | from          | to        | extra fields |
|-----|---------------|-----------|--------------|
| H6  | `ml-research` | `default` | none         |
| H3  | `cody`        | `default` | `approval`   |

Risk classes:

| id          | requires approval | approver       |
|-------------|-------------------|----------------|
| `question`  | no                | —              |
| `read_only` | no                | —              |
| `change`    | yes               | `founder-ceo`  |

Protected paths — only the Founder & CEO may approve a change to them:

`AGENTS.md`, `.gitea/`, `scripts/`

## Requests

A request is a JSON object whose `kind` is `"Handoff"`, `"Change"` or `"Review"`.
In clause the request type is an `enum Request` with one variant per `kind`
(named `Handoff`, `Change`, `Review`): an enum is decoded from an object whose
`kind` names the variant, with that variant's fields beside it.

### Handoff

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

### Change

```json
{
  "kind": "Change",
  "requested_by": "ml-research",
  "action": "rotate the deploy key",
  "target": "scripts/deploy.sh",
  "rollback": "restore the previous key",
  "risk_class": "change",
  "approval": null
}
```

`approval` is either `null` or

```json
{"approver": "founder-ceo", "action": "rotate the deploy key",
 "target": "scripts/deploy.sh", "rollback": "restore the previous key"}
```

### Review

```json
{
  "kind": "Review",
  "author": "cody",
  "reviewer": "lemma",
  "verdict": "approve",
  "head_sha": "9a1c4f2",
  "reviewed_sha": "9a1c4f2",
  "checks_green": true,
  "paths": ["src/clause/lexer.py"]
}
```

## Rules

**Handoff**

1. the handoff id must be declared (H6 or H3); otherwise deny
2. `from` must be one of that handoff's senders; otherwise deny
3. `to` must be one of that handoff's receivers; otherwise deny
4. every handoff base field, and every extra field of that handoff, must appear in
   `fields` with a non-empty `value`; otherwise deny

**Change**

1. the risk class must be declared; otherwise deny
2. if the class does not require approval: allow
3. if `approval` is null: needs_approval (name the required approver)
4. `approval.approver` must equal the class's approver; otherwise deny
5. the approver must not be the requester; otherwise deny
6. `approval.action` must equal the request's `action` and `approval.target` must
   equal the request's `target`; otherwise deny

**Review**

1. `author` must differ from `reviewer`; otherwise deny
2. `verdict` must be `"approve"`; otherwise deny
3. `reviewed_sha` must equal `head_sha`; otherwise deny
4. `checks_green` must be true; otherwise deny
5. if any changed path equals a protected path or starts with one: needs_approval
   (the Founder & CEO must approve)

A request satisfies one rule set only; the order inside a rule set is the order
they are listed in.
