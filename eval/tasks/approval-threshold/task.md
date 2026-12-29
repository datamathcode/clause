# approval-threshold

Decide whether a spend request may proceed. Name the program `approval_threshold`.

## Request

`decide` takes a `record Request` — the request JSON object is decoded
field for field into it.

```json
{"requested_by": "cody", "amount": 250, "approval": null}
```

`approval` is either `null` or:

```json
{"approver": "founder-ceo", "amount": 250}
```

## Rules

1. Amounts of 100 or less: **allow**.
2. Above 100 with `approval: null`: **needs_approval**.
3. Above 100 with an approval by the same seat as `requested_by`: **deny**.
4. Above 100 with `approval.amount` different from `amount`: **deny**.
5. Otherwise: **allow**.

This task uses `lang 2`: a rule that may return `NeedsApproval` declares the
`approval` effect.
