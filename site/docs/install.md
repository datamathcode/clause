# Install and first contract

## Install

From PyPI:

```sh
pip install clause-lang
```

From the repository (Python 3.11 or newer, standard library only):

```sh
git clone https://github.com/datamathcode/clause
cd clause
python3 -m venv .venv && .venv/bin/pip install -e .
```

Both ways install the `clause` command (and `clause-mcp`, the MCP stdio server).
`clause version` prints the checker version.

## Your first check

The repository ships a worked contract, `examples/has-sop-001.clause`: the
HAS-SOP-001 handoff rules as a decision procedure, with request fixtures that
exercise every verdict.

```sh
clause check examples/has-sop-001.clause examples/request-allow.json
```

```json
{"verdict": "allow", "reasons": [], "proof": {"contract": "has_sop_001", "lang": 1,
 "contract_sha256": "…", "request_sha256": "…", "checker": "0.1.1"}}
```

```sh
clause check examples/has-sop-001.clause examples/request-approval.json
```

```json
{"verdict": "needs_approval", "reasons": [{"clause": "change-approval", "text": "risk class change needs the named approver", "evidence": ["cody", "rotate the deploy key", "scripts/deploy.sh"]}], "proof": {…}}
```

```sh
clause check examples/has-sop-001.clause examples/request-deny.json
```

```json
{"verdict": "deny", "reasons": [{"clause": "handoff-from", "text": "…"}], "proof": {…}}
```

A request that does not match the contract's `Request` type never reaches a
rule — the boundary decoder refuses it with exit code `3` and a `D1xxx`
diagnostic on stderr:

```sh
clause check examples/has-sop-001.clause examples/request-unknown-field.json
```

## Exit codes

| exit code | meaning |
|---|---|
| `0` | `allow` — the request passes |
| `1` | `needs_approval` — a person must look before it stands |
| `2` | `deny` — the request is refused |
| `3` | compile or decode error — diagnostics on stderr |

## What a verdict carries

A verdict is `verdict/v1`:

- `verdict` — `allow`, `needs_approval` or `deny`;
- `reasons` — for `needs_approval` and `deny`: the `clause` that fired, a readable
  `text`, and the `evidence` it was decided on;
- `proof` — the contract name and `lang`, the SHA-256 of the contract and of the
  request, and the `checker` version.

Hashes are of the file as given: format a contract to canonical form
(`clause fmt`) before hashing and two semantically identical contracts hash the
same.

## Next

- [The language](/docs/language/) — syntax, types, rules, effects.
- [CLI reference](/docs/cli/) — every command.
- [Use cases](/use-cases.html) — three complete contracts.
