# review-gate

Decide whether a reviewed change may land. Name the program `review_gate`.

## Request

`decide` takes a `record Request` — the request JSON object is decoded
field for field into it.

```json
{"author": "cody", "reviewer": "lemma", "approved": true, "paths": ["src/clause/lexer.py"]}
```

## Rules

1. A seat may not review its own work: if `author` equals `reviewer`, **deny**.
2. If the review is not `approved`, **deny**.
3. If any changed path equals or starts with a protected path — `AGENTS.md`,
   `scripts/`, `.gitea/` — **needs_approval**.
4. Otherwise: **allow**.
