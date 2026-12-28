# spend-limit

Decide whether a spend amount is within the limit.

## Request

```json
{"amount": 250}
```

## Rules

1. `amount` must be between 0 and 500 inclusive.
2. Inside that range: **allow**.
3. Otherwise: **deny**.
