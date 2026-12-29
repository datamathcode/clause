# deploy-window

Decide whether a deploy may run at a given hour. Name the program `deploy_window`.

## Request

`decide` takes a `record Request` — the request JSON object is decoded
field for field into it.

```json
{"weekday": true, "hour": 12, "rollback_ready": true}
```

## Rules

1. Deploys only run Monday-Friday: if `weekday` is false, **deny**.
2. The window is 09:00-17:00 (9 <= hour < 17): outside it, **deny**.
3. The rollback plan must be ready: if not, **deny**.
4. Otherwise: **allow**.
