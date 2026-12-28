# ticket-router

Route a ticket to a queue. Name the program `ticket_router`.

## Request

`decide` takes a `record Request` — the request JSON object is decoded
field for field into it.

```json
{"id": "T-101", "area": "billing", "severity": 3, "urgent": false}
```

## Rules

1. `id` matches `^T-[0-9]+$`; `area` matches `^[a-z][a-z0-9-]*$`; `severity` is 1..5.
2. The known queues (areas) are `billing`, `platform` and `security`. Any other
   area: **deny**.
3. An urgent ticket with severity 4 or 5: **needs_approval**.
4. Otherwise: **allow**.
