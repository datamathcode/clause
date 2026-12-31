<p align="left">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/datamathcode/clause/main/assets/clause-logo-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/datamathcode/clause/main/assets/clause-logo-light.svg">
    <img alt="clause" src="https://raw.githubusercontent.com/datamathcode/clause/main/assets/clause-logo-light.svg" height="48">
  </picture>
</p>

# clause

[![CI](https://github.com/datamathcode/clause/actions/workflows/ci.yml/badge.svg)](https://github.com/datamathcode/clause/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/clause-lang?label=clause-lang)](https://pypi.org/project/clause-lang/)
[![Docs](https://img.shields.io/badge/docs-clause.datamathcode.dev%2Fdocs-blue.svg)](https://clause.datamathcode.dev/docs/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/datamathcode/clause/blob/main/LICENSE)
[![Website: clause.datamathcode.dev](https://img.shields.io/badge/website-clause.datamathcode.dev-blue.svg)](https://clause.datamathcode.dev)

> A small, total, deterministic language for contracts that decide, built for AI agents to write.

A `clause` program encodes a governance rule as a decision procedure: a typed
`Request` goes in, and a `Verdict` comes out naming the clause that fired:
`allow`, `needs_approval` or `deny`. Evaluation is total. Rules cannot call
themselves, every `match` is exhaustive, there is no `null`, and nothing reads
a clock, the environment, a file or the network, so the same program and the
same request always give the same verdict. `clause` is MIT-licensed, and the
grant places no restriction on use of the source as training data.

> [!TIP]
> Start with the [docs](https://clause.datamathcode.dev/docs/), or jump to
> [Quick start](#quick-start).

## Features

- **Total by construction.** Every program returns a verdict: rules cannot call
  themselves, `match` is exhaustive, and nothing reads a clock, the environment,
  a file or the network.
- **Repair-shaped diagnostics.** Every defect is localised to one span and,
  where the fix is mechanical, carries a byte-span replacement an agent can
  apply without inventing syntax.
- **A verdict as a proof object.** `verdict/v1` names the clause that fired
  with its reasons and evidence, and a `proof` block pins the contract and the
  request by SHA-256.
- **A closed, typed core.** Nominal records and enums, branded `opaque type`
  values, refinements from a closed catalogue (`pat`, `min`, `max`, `nonempty`),
  exhaustive `match`, no shadowing.
- **Self-describing, MCP-ready.** `clause reference --json` emits the language
  from the compiler, and `clause mcp` serves every CLI verb over stdio.

## Install

```sh
pip install clause-lang
```

That installs the `clause` and `clause-mcp` commands. Python 3.11+, stdlib
only. From a checkout: `python3 -m venv .venv && .venv/bin/pip install -e .`.

## Quick start

```sh
git clone https://github.com/datamathcode/clause
cd clause
clause check examples/has-sop-001.clause examples/request-allow.json
# {"verdict": "allow", "reasons": [], "proof": {"contract": "has_sop_001", "lang": 1,
#   "contract_sha256": "…", "request_sha256": "…", "checker": "0.1.1"}}
clause check examples/has-sop-001.clause examples/request-deny.json
# {"verdict": "deny", "reasons": [{"clause": "handoff-from", …}], "proof": {…}}
```

Exit codes: `0` allow, `1` needs_approval, `2` deny, `3` compile or decode error.

## A program

```
lang 1
program has_sop_001

opaque type SeatId = Text(pat: "^[a-z][a-z0-9-]*$");
opaque type HandoffId = Text(pat: "^H[0-9]+$");

record HandoffSpec {
  id: HandoffId,
  from: List<SeatId>,
  to: List<SeatId>,
  fields: List<Text>,
}

enum Request {
  Handoff { handoff: HandoffId, from: SeatId, to: SeatId, fields: List<Text> },
}

const handoffs: List<HandoffSpec> = [
  HandoffSpec {
    id: HandoffId("H6"),
    from: [SeatId("ml-research")],
    to: [SeatId("default")],
    fields: ["artifact", "check", "owner", "check_time", "risk_class"],
  },
];

export rule decide(r: Request): Verdict =
  match r {
    Handoff { handoff, from, to, fields } =>
      match find(handoffs, |s| s.id == handoff) {
        None => Deny { reasons: [Reason {
          clause: "handoff-unknown",
          text: "no handoff {handoff} in this contract",
          evidence: ["{handoff}"],
        }] },
        Some { value: spec } =>
          if not (contains(spec.from, from)) then
            Deny { reasons: [Reason {
              clause: "handoff-from",
              text: "seat {from} may not send handoff {handoff}",
              evidence: ["{from}", "{handoff}"],
            }] }
          else
            Allow,
      },
  };
```

`Verdict` and `Reason` come from the prelude, written in the language itself:

```
record Reason {
  clause: Text(pat: "^[a-z][a-z0-9-]*$"),
  text: Text,
  evidence: List<Text>,
}

enum Verdict {
  Allow,
  NeedsApproval { reason: Reason },
  Deny { reasons: List<Reason>(nonempty) },
}
```

`Deny` carries a non-empty list by refinement: a denial with no clause fails to
compile.

## The CLI

| command | what it does |
|---|---|
| `clause check FILE [REQUEST.json] [--format json\|text] [--fix [--dry-run]]` | check a program, and decide a request against it |
| `clause fmt FILE [--check] [--in-place]` | print the canonical form; `--check` exits 1 if not canonical |
| `clause diff FILE1 FILE2` | Added / Removed / Changed declarations, compared by canonical form |
| `clause reference [--json]` | the language reference: prelude, builtins, refinements, errors, exit codes |
| `clause errors [--json]` | the diagnostic-code registry, with which codes carry a `fix` |
| `clause holes FILE [--json]` | list typed holes (`_`) and the type each one must have |
| `clause fill FILE HOLE EXPR` | put an expression in a hole, re-check, write the file |
| `clause migrate FILE [--to 2]` | rewrite the `lang` header (adds `[approval]` where needed) |
| `clause mcp` | run the MCP stdio server (`clause-mcp` is the same) |
| `clause version` | print the version |

`clause fmt` is idempotent, and `clause diff` compares canonical forms, so
reformatting is never a semantic change. `clause check --fix` applies the
byte-span `fix` each diagnostic carries, re-checks, and repeats until the
program is clean or no fix is left (`--dry-run` prints the `fix/v1` plan and
writes nothing).

Canonical form drops `//` comments, so the readable examples keep theirs and
`examples/canonical/` holds comment-free copies that CI's `fmt-check` job gates
on.

## MCP server

`clause mcp` (also installed as `clause-mcp`) serves the same CLI verbs as MCP
tools over stdio: newline-delimited JSON-RPC 2.0, stdlib only.

| tool | arguments |
|---|---|
| `clause_check` | `file`, `request?`, `fix?`, `dry_run?`, `format?` |
| `clause_fmt` | `file`, `check?`, `in_place?` |
| `clause_diff` | `old`, `new` |
| `clause_reference` | none |
| `clause_errors` | none |
| `clause_holes` | `file` |
| `clause_fill` | `file`, `hole`, `expr` |
| `clause_migrate` | `file`, `to?` |

Each returns `{exit_code, stdout, stderr}` as the text content: the same JSON
the CLI prints (`verdict/v1`, `diags/v1`, `diag/v1`, `fix/v1`, `holes/v1`,
`reference/v1`).

```json
{"mcpServers": {"clause": {"command": "clause-mcp"}}}
```

## For agents

The whole language is available as data, emitted from the compiler so it cannot
drift from it:

```
clause reference --json    # reference/v1: prelude, builtins, refinements, 40 diagnostic codes, ~5.2 KB
clause errors --json       # errors/v1: id, kind, text, fix
clause holes FILE --json   # holes/v1: every `_` hole, its id, goal type and span
```

`_` in expression position is a typed hole: it is checked against the type its
context expects (the goal), and a program with holes type-checks but cannot be
evaluated. `clause holes` lists the goals; `clause fill` puts an expression in
one and re-checks.

`lang 2` adds **effect rows**: `rule f(x: T): R [approval] = …` declares the
only effect, `approval`, the right to return `NeedsApproval`. A rule without
the row cannot return `NeedsApproval`, and a call carries the effects of the
rule it calls. `clause migrate FILE --to 2` rewrites the header and adds the
row where it is needed.

Diagnostics go to stderr as a `diags/v1` envelope —
`{"schema": "diags/v1", "total": N, "truncated": bool, "diagnostics": [...]}` —
capped at 10 per file and 50 per run, where each entry is a `diag/v1` object.
Structured fields (`id`, `span`, `found`, `expected`, `fix`) are the API; `text`
is not. A `fix` is a byte-span replacement, so an agent can apply it without
inventing syntax.

```json
{"schema": "diag/v1", "id": "E2041", "severity": "error",
 "text": "unknown field `RiskClasss` on `Change`; did you mean `risk_class`?",
 "span": {"file": "examples/has-sop-001.clause", "start_byte": 1121, "end_byte": 1131, "line": 41, "col": 12},
 "found": {"field": "RiskClasss"},
 "expected": {"fields": ["requested_by", "action", "target", "risk_class"]},
 "fix": {"start_byte": 1121, "end_byte": 1131, "text": "risk_class"}}
```

A verdict is `verdict/v1`: the `reasons` say why, and the `proof` block says
what it was decided against.

```json
{"verdict": "deny",
 "reasons": [{"clause": "handoff-from", "text": "…", "evidence": ["…"]}],
 "proof": {"contract": "has_sop_001", "lang": 1,
           "contract_sha256": "…", "request_sha256": "…", "checker": "0.1.1"}}
```

> [!NOTE]
> Hashes are of the file as given. Format a contract to canonical form
> (`clause fmt`) before hashing and two semantically identical contracts hash
> the same.

## The type system in one table

| id | rule |
|---|---|
| T1 | records and enums are nominal |
| T2 | no implicit conversion; refinement forgetting and `{expr}` interpolation are the only two |
| T3 | `opaque type X = Text(pat: …)` is a brand: `X("lit")` is checked at compile time, `try X(e)` returns `Option<X>` |
| T4 | total: no null, no exceptions, exhaustive `match`, no recursion, types may not cycle |
| T5 | deterministic: no effectful primitive exists (no clock, env, I/O, randomness); the only effect a row may grant is `approval`, a right to return NeedsApproval (lang 2) |
| T6 | local typing: every signature written, no solver, no user generics |
| T7 | no shadowing |
| T8 | refinements come from a closed catalogue: `pat`, `min`, `max`, `nonempty` |
| T9 | constraints that matter are types (`List<Reason>(nonempty)`) |

## Eval

`eval/` measures the two claims behind the design: how many repair turns and
tokens a model needs to get the HAS-SOP-001 contract right in `clause` versus
in Python, on the same 25 fixtures and with the same checker loop; and how many
injected semantic defects `clause check` rejects before any fixture runs. See
[`eval/README.md`](https://github.com/datamathcode/clause/blob/main/eval/README.md)
and [`eval/RESULTS.md`](https://github.com/datamathcode/clause/blob/main/eval/RESULTS.md).
The numbers are rendered by
[`eval/dashboard.py`](https://github.com/datamathcode/clause/blob/main/eval/dashboard.py)
into
[`eval/results/dashboard.html`](https://github.com/datamathcode/clause/blob/main/eval/results/dashboard.html);
every figure comes from the JSON and CI fails if the page is stale. The tiered
multi-task suite (`eval/tasks/`: 8 tasks across smoke, core, stretch and
frontier, run by `eval/suite.py`) is the solved-rate benchmark, and
`eval/suite.py --selftest` validates it in CI.

## Use cases

[`use-cases/`](https://github.com/datamathcode/clause/tree/main/use-cases) holds
three decision procedures rebuilt from recorded agent failures: a tool call
outside its grant, a destructive action during a code freeze, and a high-risk
decision finalized without real oversight. Each has fixtures, an
expected-verdict manifest and tests.
[`use-cases/EVIDENCE.md`](https://github.com/datamathcode/clause/blob/main/use-cases/EVIDENCE.md)
cites the source behind every number, marks which are vendor surveys, and
states what would falsify each case. Two more cases (agent spend authority,
deployment change gates) are mapped but deferred.

## The gaps this fills

The December-2026 survey of the agentic-language class
([§6](https://github.com/datamathcode/clause/blob/main/research/agentic-programming-languages/REPORT.md))
lists four things no entry in it ships. `clause` is built to fill them; each
claim, the measurement behind it and what would falsify it are in
[`GAPS.md`](https://github.com/datamathcode/clause/blob/main/research/agentic-programming-languages/GAPS.md).

| gap | status |
|---|---|
| **A verdict as a proof object** | filled: `verdict/v1` carries the reasons and a `proof` block (contract and request hashes) |
| **A defect-detection score** | filled and published: 3/16 injected defects rejected by the checker alone, 12/16 by fixtures, 1 caught by nothing |
| **Self-description in the decision's own vocabulary** | half: the registry is emitted from the compiler; compile diagnostic ids are still `E`/`D` codes |
| **Evidence under perturbation** | open: `clause diff` exists, no contract-edit benchmark yet |

## Documentation

- [Docs](https://clause.datamathcode.dev/docs/): install, language, CLI, MCP, diagnostics, eval
- [Design spec](https://github.com/datamathcode/clause/blob/main/docs/superpowers/specs/2026-12-28-clause-design.md) (v1.0.0): grammar, type rules, `diag/v1`; [spec changelog](https://github.com/datamathcode/clause/blob/main/docs/superpowers/specs/CHANGELOG.md)
- [Changelog](https://github.com/datamathcode/clause/blob/main/CHANGELOG.md)
- [Eval README](https://github.com/datamathcode/clause/blob/main/eval/README.md) and [results](https://github.com/datamathcode/clause/blob/main/eval/RESULTS.md)
- [Research report](https://github.com/datamathcode/clause/blob/main/research/agentic-programming-languages/REPORT.md) and [gap register](https://github.com/datamathcode/clause/blob/main/research/agentic-programming-languages/GAPS.md)
- [v0.1 build plan](https://github.com/datamathcode/clause/blob/main/docs/superpowers/plans/2026-12-28-clause-plan.md)

## Project layout

```
src/clause/   lexer, parser, checker, decoder, evaluator, printer, reference tables, CLI
assets/       the light/dark clause logo SVGs used in the README header
site/         the static site at clause.datamathcode.dev, including /docs/ (scripts/build_docs.py)
docs/         the design spec (grammar, type rules, diag/v1) and the v0.1 plan
examples/     the HAS-SOP-001 program and its request fixtures; change-approval.clause (lang 2, effect rows)
examples/canonical/  comment-free canonical copies, gated by CI `fmt-check`
eval/         the authoring eval (clause vs Python), the defect-detection benchmark, the multi-task suite (tasks/)
use-cases/    three decision contracts built from recorded agent failures: tool grants, destructive actions, oversight
research/     the frontier survey and the gap register this design is measured against
tests/        stdlib unittest
```

## Development

```
python3 -m unittest discover -s tests -v
```

Stdlib only, Python 3.11+. CI runs 3.11–3.13 on every push.

## Status

v0.1.1 is the latest release. On `main` since: the spec at v1.0.0 with its own
changelog, `E2008` for identifier naming, the `diags/v1` envelope, and the
docs site at `/docs/`. Deferred: doc-comment export and the shared `diag/v1`
emitter.
