# The language

One file is one program. It starts with a `lang` header, names the program,
declares types, constants and rules, and must export one `decide` rule:

```
export rule decide(r: <RequestType>): Verdict [approval]
```

A request of `<RequestType>` goes in, a `Verdict` comes out. There are no
imports; the prelude (`Reason`, `Verdict`) is implicit.

## A complete program

```clause
lang 2
program refund_gate

opaque type OrderId = Text(pat: "^ord-[0-9]+$");

record Request {
  order: OrderId,
  amount: Int,
  operator: Text,
  approver: Option<Text>,
  ticket: Option<Text>,
}

const operators: List<Text> = ["billing-agent", "support-agent"];

export rule decide(r: Request): Verdict [approval] =
  if not contains(operators, r.operator) then
    Deny { reasons: [Reason {
      clause: "operator-unknown",
      text: "operator {r.operator} may not issue refunds",
      evidence: [r.operator],
    }] }
  else
    if r.amount > 500 then
      match r.ticket {
        None => NeedsApproval { reason: Reason {
          clause: "refund-needs-ticket",
          text: "refund of {r.amount} over 500 needs a ticket",
          evidence: ["{r.order}", "ticket"],
        } },
        Some { value: ticket } =>
          match r.approver {
            None => NeedsApproval { reason: Reason {
              clause: "refund-needs-approver",
              text: "refund of {r.amount} on ticket {ticket} needs an approver",
              evidence: ["{r.order}", ticket],
            } },
            Some { value: who } =>
              if who == r.operator then
                Deny { reasons: [Reason {
                  clause: "self-approval",
                  text: "{who} raised and approved the same refund",
                  evidence: [who, "{r.order}"],
                }] }
              else
                Allow,
          },
      }
    else
      Allow;
```

`"{r.order}"` is interpolation: an `OrderId` is a text but it is *not* a `Text`
(see [brands](#brands)), so it is widened explicitly with `{…}`.

## Identifiers and layout

- Identifiers are ASCII. Values, functions and fields are `lower_snake`; types and
  constructors are `UpperCamel`. A leading `_` marks a value that is deliberately
  unused. A name that breaks the rule is `E2008`; a non-ASCII character is a
  lexical error (`E1001`).
- Braces, never indentation — whitespace and newlines are insignificant.
- `//` starts a line comment; there are no block comments.
- The parser tolerates a trailing comma in any list, a trailing `;` after a block's
  last expression, an arm whose body ends with `}`, CRLF and a BOM — and is strict
  everywhere else. `clause fmt` prints the one canonical form.

## Declarations

| declaration | form |
|---|---|
| brand | `opaque type Name = Text(pat: "…");` |
| alias | `type Name = OtherType;` |
| record | `record Name { field: Type, … }` |
| enum | `enum Name { Variant, Variant { field: Type, … } }` |
| constant | `const name: Type = expr;` |
| rule | `[export] rule name(param: Type, …): Type [effects] = expr;` |

Record and variant fields are always named: construction is
`Variant { field: expr }` and matching is `Variant { field: pattern }`, both with
punning (`Handoff { from, to }`). There is no positional form, so two same-typed
fields cannot be silently swapped.

## Types

`Bool`, `Int`, `Text`, `List<T>`, `Option<T>`, records, enums, and opaque brands.

| rule | what it means |
|---|---|
| T1 | records and enums are **nominal**: two records with identical fields are different types |
| T2 | no implicit conversion, with two exceptions: refinement forgetting, and `{expr}` interpolation (which widens to `Text`) — **a brand never forgets** |
| T3 | `opaque type X = Text(pat: …)` is a brand: `X("lit")` is checked at compile time; `try X(e)` returns `Option<X>` and checks at run time |
| T4 | total: no `null`, no exceptions, no recursion, exhaustive `match` |
| T5 | deterministic: no clock, environment, I/O or randomness anywhere |
| T6 | local typing: every signature is written; no solver, no user generics |
| T7 | no shadowing; an unused `let` is a `W2001` warning |
| T8 | refinements come from a closed catalogue: `pat`, `min`, `max`, `nonempty` |
| T9 | constraints that matter are types: `Deny { reasons: List<Reason>(nonempty) }` |

### Refinements

`pat` on `Text` (a regex matched against the whole string), `min`/`max` on `Int`,
`nonempty` on `List`. A refinement is satisfied only by a literal that validates
at compile time, a value decoded at the JSON boundary, or a brand constructor
under `try`. There is no cast.

### Brands

An `opaque type` is a distinct type whose constructor checks a literal argument at
compile time, while `try` checks a value at run time and returns an `Option`:

```clause
opaque type SeatId = Text(pat: "^[a-z][a-z0-9-]*$");

const ops: List<SeatId> = [SeatId("ops-agent")];

export rule decide(r: Request): Verdict =
  match try SeatId(r.operator) {
    None => Deny { reasons: [Reason {
      clause: "seat-unknown",
      text: "{r.operator} is not a seat",
      evidence: [r.operator],
    }] },
    Some { value: seat } =>
      if contains(ops, seat) then Allow else Deny { reasons: [Reason {
        clause: "seat-not-ops",
        text: "{seat} is not an ops seat",
        evidence: ["{seat}"],
      }] },
  };
```

A brand value does not widen to `Text` implicitly; interpolate it (`"{seat}"`)
where text is needed. `SeatId(r.operator)` — a non-literal argument — is a compile
error; that is what `try` is for.

## Expressions

- Literals: integers, double-quoted text (`\"`, `\\`, `\n`, `\t`, `\{` escapes;
  `{expr}` interpolation), `true`/`false`, and lists `[a, b, c]`.
- Blocks: `{ let x: T = e; …; result }`.
- Conditional: `if c then a else b` — every `if` has an `else`.
- Comparisons do not chain: `a < b < c` is `E1004`.
- `match` is exhaustive. Patterns: `_`, `true`/`false`, a unit variant, a variant
  with named sub-patterns (`Some { value: x }`, `Handoff { from, to }` punned),
  or a `lower_snake` binding. An `UpperCamel` name that is not a variant of the
  scrutinee is `E2007`, never a binding.
- Lambdas `|x| expr` are allowed only as a builtin argument and cannot escape.
- `_` in expression position is a typed hole: it type-checks and cannot be
  evaluated; `clause holes` lists its goal type and `clause fill` fills it.

## Builtins

The catalogue is closed; adding an entry is a spec change.

{{builtins_table}}

`len` of a `Text` is its number of Unicode code points — the same measure `pat`
matches against.

## Effect rows (lang 2)

A rule may carry an effect row after its return type:

```clause
rule sender_ok(from: SeatId): Bool [approval] = …;
```

`approval` is the only effect: the right to return `NeedsApproval`.

- A rule without `approval` may not construct `NeedsApproval` (`E3013`, carrying a
  `fix` that appends `[approval]` to the rule).
- Calling a rule that has `approval` requires `approval` in the caller's row.
- An effect row in a `lang 1` file is `E1005`; an unknown effect is `E3014`.
- `clause migrate FILE --to 2` rewrites the header and adds the row where needed.

An effect is a capability, not an operation: nothing was added that reads a clock,
the environment, a file or the network.

## Totality and determinism

`match` is exhaustive, the rule call graph is acyclic, types may not cycle, and
there is no `null`, `panic` or exception. The language has no clock, environment,
I/O, randomness, map type or float — so the same contract and the same request
always give the same verdict.

## The prelude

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

`Deny`'s payload is a non-empty list by refinement, so a deny that names no clause
does not compile.
