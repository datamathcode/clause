# The contract to implement

Implement the Change half of HAS-SOP-001 as a program that answers one question
for a request: **allow**, **needs_approval** or **deny**. Name the program
`has_sop_001_change_record`.

## Fixed contract data

Seats: `founder-ceo`, `ml-research`, `cody`, `default`, `lemma`

Risk classes:

| id          | requires approval | approver       |
|-------------|-------------------|----------------|
| `question`  | no                | —              |
| `read_only` | no                | —              |
| `change`    | yes               | `founder-ceo`  |

## Requests

A request is a plain JSON object — there is no `kind` field. In clause the request
type is `record Request`, declared with these fields:

```json
{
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

## Rules

1. the risk class must be declared; otherwise deny
2. if the class does not require approval: allow
3. if `approval` is null: needs_approval (name the required approver)
4. `approval.approver` must equal the class's approver; otherwise deny
5. the approver must not be the requester; otherwise deny
6. `approval.action` must equal the request's `action` and `approval.target` must
   equal the request's `target`; otherwise deny

The order is the order the rules are listed in.

## What correct means

The program is graded by running it against request fixtures and comparing its
verdict with the expected one. A program that compiles but returns the wrong
verdict on any fixture is not correct. Write it in one fenced `clause` block.
