# MCP server

`clause mcp` (also installed as `clause-mcp`) serves the CLI verbs as MCP tools
over stdio — newline-delimited JSON-RPC 2.0, standard library only.

```json
{"mcpServers": {"clause": {"command": "clause-mcp"}}}
```

## Tools

Every tool is the CLI verb, unchanged. Each returns
`{exit_code, stdout, stderr}` as text content — the same JSON the CLI prints
(`verdict/v1`, `diags/v1`, `diag/v1`, `fix/v1`, `holes/v1`, `reference/v1`), with
the CLI's exit codes: `0` allow, `1` needs_approval, `2` deny, `3` diagnostics.

| tool | arguments |
|---|---|
| `clause_check` | `file`, `request?`, `fix?`, `dry_run?`, `format?` |
| `clause_fmt` | `file`, `check?`, `in_place?` |
| `clause_diff` | `old`, `new` |
| `clause_reference` | — |
| `clause_errors` | — |
| `clause_holes` | `file` |
| `clause_fill` | `file`, `hole`, `expr` |
| `clause_migrate` | `file`, `to?` |

`clause_check` is the one an agent loops on: it returns the verdict, or the
`diags/v1` envelope on stderr with structured fields (`id`, `span`, `found`,
`expected`, `fix`) — read `id`, `found` and `expected`, not `text`.

## Example session

```json
→ {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
← {"jsonrpc": "2.0", "id": 1, "result": {"tools": [ … ]}}

→ {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
   "params": {"name": "clause_check",
              "arguments": {"file": "examples/has-sop-001.clause",
                            "request": "examples/request-deny.json"}}}
← {"jsonrpc": "2.0", "id": 2, "result": {"content": [{"type": "text",
     "text": "{\"exit_code\": 2, \"stdout\": \"{\\\"verdict\\\": \\\"deny\\\", …}\", \"stderr\": \"\"}"}]}}
```

## When not to use MCP

`clause check` from a shell does the same thing with less ceremony; MCP exists for
assistants that only have a tool-call loop. Both run the same code in-process.
