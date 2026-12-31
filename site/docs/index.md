# Documentation

`clause` is a small, total, deterministic language for contracts that decide.
A program exports one rule — `decide(req: T): Verdict` — and a typed request goes
in; a `Verdict` comes out naming the clause that fired.

There are no loops, no recursion, no effects and no `null`, and nothing can fail
at run time. The same request and the same program always give the same verdict,
with a proof block that pins the contract and the request by SHA-256.

## The three verdicts

| verdict | exit code | when |
|---|---|---|
| `Allow` | `0` | the request passes every clause |
| `NeedsApproval` | `1` | a person must look before the action stands |
| `Deny` | `2` | a clause refuses the request, with at least one reason |

A `Verdict` comes from the prelude, written in the language itself:

```clause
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

`Deny`'s payload is a non-empty list by refinement, so a deny that names no
clause is a compile error, not a convention.

## How these docs are organised

| page | what it covers |
|---|---|
| [Install and first contract](/docs/install/) | install from PyPI or the repo, run the worked example, exit codes |
| [The language](/docs/language/) | programs, types and brands, rules and match, builtins, effects |
| [CLI reference](/docs/cli/) | every `clause` command and what it prints |
| [MCP server](/docs/mcp/) | `clause mcp` and its tool table for agents |
| [Diagnostics](/docs/diagnostics/) | `diags/v1` / `diag/v1`, the forty codes, the fixable set |
| [Evaluation](/docs/eval/) | what the eval measures and where the numbers live |

## Get the code

- Source: <https://github.com/datamathcode/clause> (MIT licensed)
- Package: <https://pypi.org/project/clause-lang/>
- Use cases: [three decision contracts built from recorded agent failures](/use-cases.html)
- Design spec: [`docs/superpowers/specs/2026-12-28-clause-design.md`](https://github.com/datamathcode/clause/blob/main/docs/superpowers/specs/2026-12-28-clause-design.md)

> [!NOTE]
> Everything a program can use is also emitted as data from the compiler:
> `clause reference --json`, `clause errors --json` and `clause holes FILE --json`.
> The tables on these pages are generated from those calls where they can be.
