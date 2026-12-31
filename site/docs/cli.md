# CLI reference

`clause` checks a program without running anything else, and with a request JSON
it decodes the request, evaluates the `decide` rule and prints a verdict.

## Exit codes

| code | meaning |
|---|---|
| `0` | `allow` — or a check with no diagnostics |
| `1` | `needs_approval` |
| `2` | `deny` |
| `3` | compile or decode error — diagnostics on stderr |

## Diagnostics on stderr

Every diagnostic stream is a `diags/v1` envelope:

```json
{"schema": "diags/v1", "total": 1, "truncated": false, "diagnostics": [ { "schema": "diag/v1", … } ]}
```

capped at 10 per file and 50 per run; `total` is the count before capping and
`truncated` says whether anything was dropped. `--format text` renders the same
objects with a caret line and names how many were not shown. See
[Diagnostics](/docs/diagnostics/).

## Commands

### `clause check FILE [REQUEST.json]`

Check a program, and if a request is given, decide it. Options:

- `--format json|text` — diagnostics format (default `json`);
- `--fix` — apply the byte-span fixes diagnostics carry, re-check, repeat until
  the program is clean or no fix is left;
- `--dry-run` — with `--fix`, print the `fix/v1` plan (`applied`, `rounds`,
  `remaining`) and write nothing.

```sh
clause check examples/has-sop-001.clause examples/request-deny.json
# exit 2, stdout: {"verdict": "deny", "reasons": [...], "proof": {...}}
```

### `clause fmt FILE [--check] [--in-place]`

Print the canonical form. `--check` exits `1` when the file is not canonical;
`--in-place` writes it back. Canonical form is semantic-only (it drops `//`
comments) and idempotent: `fmt(fmt(x)) == fmt(x)`.

### `clause diff FILE1 FILE2`

Added / Removed / Changed declarations, compared by canonical form — so
reformatting is never a semantic change.

### `clause holes FILE [--json]`

List typed holes (`_`) and the type each one must have. `--json` emits `holes/v1`.

### `clause fill FILE HOLE EXPR`

Put `EXPR` in hole `HOLE` (ids come from `clause holes`), re-check, and write the
file.

### `clause migrate FILE [--to 2]`

Rewrite the `lang` header (default `2`) and run the fix loop — a `lang 1` contract
that returns `NeedsApproval` gets the `[approval]` row its rules need.

### `clause reference [--json]`

The language as data — prelude, builtins, refinements, the entry-point shape,
`lang` versions, exit codes and the diagnostic codes — as `reference/v1` JSON.

### `clause errors [--json]`

The diagnostic-code registry (`errors/v1`): `id`, `kind`, `text`, and whether the
code carries a `fix`.

### `clause mcp`

Run the MCP stdio server. See [MCP server](/docs/mcp/).

### `clause version`

Print the checker version (the `checker` field of every verdict's `proof`).

## Data emitted for agents

```sh
clause reference --json
clause errors --json
clause holes FILE --json
```

Structured fields (`id`, `span`, `found`, `expected`, `fix`) are the API; `text`
is not. A `fix` is a byte-span replacement, so an agent can apply it without
inventing syntax.
