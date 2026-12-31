# Documentation

`clause` is a small, total, deterministic language for contracts that decide.
A program exports one rule, `decide(req: T): Verdict`: a typed request goes in,
and a `Verdict` comes out naming the clause that fired.

Evaluation is total, so a program always returns a verdict: rules cannot call
themselves, every `match` is exhaustive, and there is no `null`. Nothing reads a
clock, the environment, a file or the network. The same program and the same
request always give the same verdict, with a proof block that pins the contract
and the request by SHA-256.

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

`Deny` carries a non-empty list by refinement, so a denial with no clause
fails to compile.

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
