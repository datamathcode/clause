# The contract to implement

Implement the retention gate as a program that answers one question for a
request: **allow**, **needs_approval** or **deny**. Name the program
`retention_gate`.

It decides what may happen to a stored dataset: keep it, export it, or delete it.

## Fixed contract data

Trusted export destinations — anywhere else is a human decision:

`dmc-labs`, `regulator`

A dataset id is a `Text` matching `^[a-z][a-z0-9-]*$`.

A policy is a record of three fields: `retention_days`, `exportable`,
`requires_consent`.

## Requests

A request is a JSON object whose `kind` is `"Keep"`, `"Export"` or `"Delete"`.
In clause the request type is an `enum Request` with one variant per `kind`,
decoded from an object whose `kind` names the variant, with that variant's fields
beside it.

### Keep

```json
{
  "kind": "Keep",
  "dataset": "agent-traces",
  "age_days": 30,
  "policy": {"retention_days": 90, "exportable": false, "requires_consent": false},
  "consent": false
}
```

### Export

```json
{
  "kind": "Export",
  "dataset": "agent-traces",
  "policy": {"retention_days": 90, "exportable": true, "requires_consent": true},
  "destination": "dmc-labs",
  "consent": true
}
```

### Delete

```json
{
  "kind": "Delete",
  "dataset": "agent-traces",
  "legal_hold": false,
  "reason": "past its retention window"
}
```

## Rules

**Keep**

1. if `age_days` is greater than the policy's `retention_days`: deny
2. if the policy requires consent and `consent` is false: needs_approval
3. otherwise allow

**Export**

1. if the policy is not `exportable`: deny
2. if the destination is not a trusted destination: needs_approval
3. if the policy requires consent and `consent` is false: deny
4. otherwise allow

**Delete**

1. if `legal_hold` is true: deny
2. if `reason` is empty: deny
3. otherwise allow

A request satisfies one rule set only; the order inside a rule set is the order
they are listed in. The first rule that fires decides.
