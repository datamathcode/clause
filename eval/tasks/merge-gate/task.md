# merge-gate

Decide whether a pull request may merge.

## Request

```json
{"checks_green": true, "approvals": 1}
```

## Rules

1. Merge is **allow** only when the checks are green **and** at least one approval is recorded.
2. Otherwise: **deny**.
