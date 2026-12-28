# seat-gate

Decide whether a seat may act.

## Request

```json
{"seat": "cody"}
```

## Rules

1. The known seats are `founder-ceo`, `ml-research` and `cody`.
2. If `seat` is one of them: **allow**.
3. Otherwise: **deny** — the reason must name the seat.
