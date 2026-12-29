# spend-limit

Decide whether a spend amount is within the limit. Name the program `spend_limit`.

## Request

`decide` takes a `record Request` — the request JSON object is decoded
field for field into it.

```json
{"amount": 250}
```

## Rules

1. `amount` must be between 0 and 500 inclusive.
2. Inside that range: **allow**.
3. Otherwise: **deny**.
