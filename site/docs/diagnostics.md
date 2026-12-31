# Diagnostics

Every defect the compiler or the JSON boundary decoder finds is a `diag/v1`
object; a run's diagnostics are wrapped in a `diags/v1` envelope.

## `diags/v1` — the stream

Diagnostics go to stderr as one JSON object:

```json
{"schema": "diags/v1", "total": 12, "truncated": true, "diagnostics": [ { "schema": "diag/v1", … } ]}
```

- `total` — the number of diagnostics before capping;
- `truncated` — `true` when the caps dropped any;
- `diagnostics` — at most **10 per file** and **50 per run**, in deterministic order
  (file, then start byte, then code).

`--format text` renders the same objects with a caret line and prints
`N more diagnostic(s) not shown` when capped.

## `diag/v1` — the object

```json
{"schema": "diag/v1", "id": "E2041", "severity": "error",
 "text": "unknown field `RiskClasss` on `Change`; did you mean `risk_class`?",
 "span": {"file": "examples/has-sop-001.clause", "start_byte": 1121, "end_byte": 1131, "line": 41, "col": 12},
 "found": {"field": "RiskClasss"},
 "expected": {"fields": ["requested_by", "action", "target", "risk_class"]},
 "fix": {"start_byte": 1121, "end_byte": 1131, "text": "risk_class"}}
```

- `id`, `span`, `found`, `expected`, `fix` are the API; `text` is for a reader.
- `severity` is `error` or `warning` (unused binding `W2001`, unreachable arm
  `W4002`).
- `span` is a byte range plus line and column.
- `fix` is a **byte-span replacement**: apply `text` over `start_byte`–`end_byte`.
  `clause check --fix` applies them in a loop.
- Decode errors (`D1xxx`) carry `path` (a JSON path) instead of a source span.

## Codes by range

| range | kind | codes |
|---|---|---|
| `E1xxx` | syntax | `E1001` unexpected token, `E1002` unsupported `lang` version, `E1003` bad literal, `E1004` chained comparison, `E1005` an effect row needs `lang 2` |
| `E2xxx` | names | `E2001` unknown name, `E2002` duplicate declaration, `E2003` unknown type, `E2004` duplicate field, `E2005` missing field, `E2006` reserved name, `E2007` unknown variant, `E2008` bad identifier name, `E2041` unknown field |
| `E3xxx` | types | `E3001` mismatch, `E3002` arity, `E3004` empty list needs an expected type, `E3005` refinement rejected, `E3006` brand constructor needs a literal, `E3007` empty where `nonempty` required, `E3008` bad `decide` signature, `E3009` field access on non-record, `E3010` `try` on a non-brand, `E3011` hole needs an expected type, `E3012` cannot evaluate a program with holes, `E3013` an effect is required and not declared, `E3014` unknown effect |
| `E4xxx` | matching | `E4001` non-exhaustive match, `E4002` match on a type that cannot be matched, `W4002` unreachable arm |
| `W2xxx` | warnings | `W2001` unused binding |
| `E5xxx` | recursion | `E5001` type cycle, `E5002` rule recursion |
| `D1xxx` | decode | `D1000` malformed JSON, `D1001` missing field, `D1002` wrong JSON type, `D1003` unknown field, `D1004` refinement rejected, `D1005` unknown variant, `D1006` type is not decodable |

Codes are append-only: they are never reused or renumbered.

## The fixable set

`fix` is populated for six codes: `E2001` unknown name, `E2003` unknown type,
`E2007` unknown variant, `E2041` unknown field, `E3006` brand constructor that
needs `try` (wrapped around the call), and `E3013` missing effect (appended as
`[approval]` to the rule's return type). The same set is reported by
`clause errors --json` and `clause reference --json`.

## The registry

Generated from the compiler's own table (`clause errors --json`):

{{errors_table}}
