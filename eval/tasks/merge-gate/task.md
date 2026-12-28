# merge-gate

Decide whether a pull request may merge. Name the program `merge_gate`.

## Request

`decide` takes a `record Request` — the request JSON object is decoded
field for field into it.

```json
{"checks_green": true, "approvals": 1}
```

## Rules

1. Merge is **allow** only when the checks are green **and** at least one approval is recorded.
2. Otherwise: **deny**.
