# clause

A small, total, deterministic language for contracts that decide — built for AI
agents to write.

`clause` programs encode a governance rule as a decision procedure: a typed
`Request` goes in, a `Verdict` comes out (`allow`, `needs_approval`, `deny`),
with the clause that fired. There are no loops, no recursion, no effects, no
null, and no way to fail at run time: evaluation is total by construction, so
the same request and the same program always give the same verdict.

## The idea

Three readers, and what the language owes each one:

| reader | what they do | what the language owes them |
|---|---|---|
| agent | writes the program, then reads an error and edits | every defect localised to one span, with a machine-applicable fix |
| evaluator | runs it with no model, no clock, no network | totality and determinism as type-level properties |
| auditor | reads what was decided | one canonical form, and a verdict that names the clause that fired |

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

`Deny`'s payload is a non-empty list by refinement, so "a deny must name a
clause" is a compile error when violated, not a convention.

## Try it

```
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/clause check examples/has-sop-001.clause examples/request-allow.json
# {"verdict": "allow", "reasons": [], "proof": {"contract": "has_sop_001", "lang": 1,
#   "contract_sha256": "…", "request_sha256": "…", "checker": "0.1.0"}}
.venv/bin/clause check examples/has-sop-001.clause examples/request-deny.json
# {"verdict": "deny", "reasons": [{"clause": "handoff-from", …}], "proof": {…}}
```

Exit codes: `0` allow, `1` needs_approval, `2` deny, `3` compile or decode error
(diagnostics on stderr as `diag/v1` JSON). Pass `--format text` for a caret
rendering.

`clause fmt` prints a program in canonical form; `--check` exits 1 if a file is
not canonical and `--in-place` rewrites it. `clause diff` compares two programs by
canonical form, so reformatting is never a semantic change:

```
.venv/bin/clause fmt --check examples/has-sop-001.clause   # exit 1: not canonical
.venv/bin/clause fmt --in-place examples/has-sop-001.clause
.venv/bin/clause diff old.clause new.clause                 # Added/Removed/Changed decls
```

## The type system in one table

| id | rule |
|---|---|
| T1 | records and enums are nominal |
| T2 | no implicit conversion; refinement forgetting and `{expr}` interpolation are the only two |
| T3 | `opaque type X = Text(pat: …)` is a brand: `X("lit")` is checked at compile time, `try X(e)` returns `Option<X>` |
| T4 | total: no null, no exceptions, exhaustive `match`, no recursion, types may not cycle |
| T5 | deterministic: no effect syntax exists; no map type; no floats |
| T6 | local typing: every signature written, no solver, no user generics |
| T7 | no shadowing |
| T8 | refinements come from a closed catalogue: `pat`, `min`, `max`, `nonempty` |
| T9 | constraints that matter are types (`List<Reason>(nonempty)`) |

## Errors

Every diagnostic — compile, decode, or the reason a verdict fired — is one
`diag/v1` object. Structured fields (`id`, `span`, `found`, `expected`, `fix`) are
the API; `text` is not. A `fix` is a byte-span replacement, so an agent can apply
it without inventing syntax.

```json
{"schema": "diag/v1", "id": "E2041", "severity": "error",
 "text": "unknown field `RiskClasss` on `Change`; did you mean `risk_class`?",
 "span": {"file": "examples/has-sop-001.clause", "start_byte": 1121, "end_byte": 1131, "line": 41, "col": 12},
 "found": {"field": "RiskClasss"},
 "expected": {"fields": ["requested_by", "action", "target", "risk_class"]},
 "fix": {"start_byte": 1121, "end_byte": 1131, "text": "risk_class"}}
```

See the design doc for the full code map and grammar.

## Eval

`eval/` measures the hypothesis behind the design: how many repair turns and
tokens a model needs to get the HAS-SOP-001 contract right in `clause` versus in
Python, on the same 25 fixtures, with the same checker loop. See
[`eval/README.md`](eval/README.md), and [`eval/results/`](eval/results/) for the
runs.

## Status

v0.1.0 — lexer, parser, checker, JSON boundary decoder, evaluator, CLI
(`check`, `fmt`, `diff`, `version`). Deferred: `clause migrate`, doc-comment
export, and the shared `diag/v1` emitter.

## Develop

```
python3 -m unittest discover -s tests -v
```

Stdlib only, Python 3.11+. CI runs 3.11–3.13.

## Design

- [`docs/superpowers/specs/2026-12-28-clause-design.md`](docs/superpowers/specs/2026-12-28-clause-design.md) — syntax, type system, `diag/v1`
- [`docs/superpowers/plans/2026-12-28-clause-plan.md`](docs/superpowers/plans/2026-12-28-clause-plan.md) — v0.1 build plan

## License

MIT.
