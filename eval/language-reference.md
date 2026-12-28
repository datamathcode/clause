# clause language reference (`lang 1`)

A clause program is one file. It has no imports, no loops, no mutation, no
exceptions, no `null`, and no I/O. It exports exactly one rule:

```
export rule decide(r: <RequestType>): Verdict
```

`Verdict` and `Reason` are in the prelude:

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

## File shape

```
lang 1
program my_program

// declarations follow
```

`lang 1` is the grammar version. `program` takes a lower_snake name.

## Declarations

```
opaque type SeatId = Text(pat: "^[a-z][a-z0-9-]*$");   // a brand
type Count = Int;                                       // a transparent alias
record Pair { a: Text, b: Int }                         // fields separated by commas
enum Step { First, Second { value: Int } }              // a variant may carry named fields
const base: Int = 3;                                    // evaluated at load time, in order
rule helper(a: Text): Bool = a == "x";                  // a function; no recursion
export rule decide(r: Request): Verdict = Allow;        // the entry point
```

## Types

`Bool`, `Int`, `Text`, `List<T>`, `Option<T>`, and the records, enums and brands
you declare. There are no user generics and no floats.

Refinements, from a closed set:

- `Text(pat: "^[a-z]+$")` — the whole string matches the regular expression
- `Int(min: 0, max: 9)`
- `List<T>(nonempty)`

A brand (`opaque type SeatId = Text(pat: "…")`) is a distinct type. You make one
with `SeatId("ml-research")` — a **literal**, checked at compile time — or with
`try SeatId(v)`, which returns `Option<SeatId>`. A brand value never becomes a
plain `Text` except inside `"{x}"` interpolation.

## Expressions

| form | meaning |
|---|---|
| `1`, `"text"`, `"hi {name}"`, `true`, `[a, b]` | literals; `{expr}` interpolates a Text, Int, Bool, brand or variant name |
| `Name { field: value, other: value }` | a record, or an enum variant — every field must be named (no positional form) |
| `None`, `Some { value: x }` | `Option<T>` |
| `r.field` | field access on a record or a variant |
| `if c then a else b` | both branches have the same type |
| `match e { P => expr, ... }` | **must** cover every variant of the enum / `Option` / `Bool`; arms are comma-separated, and the comma may be omitted after an arm whose body ends with `}` |
| `{ let x: T = e; ...; body }` | block; no shadowing — a name binds once |
| `\|x\| expr` | a function; only valid as the 2nd argument of `all`, `any`, `find`, `filter`, `map` |
| `try Brand(e)` | a checked brand: `Option<Brand>` |
| `==` `!=` `<` `<=` `>` `>=` | comparisons; they do not chain (`a < b < c` is an error); `==` compares values structurally |
| `and` `or` `not`, `+` `-` | Bool, and Int arithmetic |

Patterns: `_` (anything), a lower_snake name (a binding), `true` / `false`, or
`Variant { field, other: sub }` — naming the variant's fields, with punning
(`Handoff { from, to }` binds `from` and `to`). A unit variant is written bare.
An `UpperCamel` name in pattern position must be a variant of the scrutinee; it
is never a binding.

Builtins:

```
len(xs)                       -> Int
contains(xs, x)               -> Bool
all(xs, |x| …)                -> Bool
any(xs, |x| …)                -> Bool
find(xs, |x| …)               -> Option<T>
filter(xs, |x| …)             -> List<T>
map(xs, |x| …)                -> List<U>
starts_with(text, prefix)     -> Bool
ends_with(text, suffix)       -> Bool
```

## What the checker enforces

- Every top-level signature is written; `let` types are optional.
- `match` is exhaustive, and the arms agree in type.
- No shadowing: a name is bound once.
- No recursion (a rule may not call itself, directly or through others), no loops.
- A brand value only comes from a literal constructor or `try`.
- A field refined as `Text(pat: …)` takes a literal that matches, or a value of
  exactly that refined type — a plain `Text` variable does not fit. This applies
  to `Reason.clause`.
- `Deny` needs at least one `Reason` (`reasons: List<Reason>(nonempty)`); `[]` is
  an error.

## Checking a program

```
clause check contract.clause [request.json]
```

| exit | meaning |
|---|---|
| 0 | allow (or, without a request, the program checks) |
| 1 | needs_approval |
| 2 | deny |
| 3 | compile or decode error |

With a request, stdout is the verdict:

```json
{"verdict": "deny", "reasons": [{"clause": "handoff-from", "text": "…", "evidence": ["…"]}]}
```

Diagnostics go to stderr as a JSON array of `diag/v1` objects. `--format text`
renders them with a caret. Each object looks like:

```json
{"schema": "diag/v1", "id": "E2041", "severity": "error",
 "text": "unknown field `fromm` on `Handoff`; did you mean `from`?",
 "span": {"file": "contract.clause", "start_byte": 810, "end_byte": 815, "line": 31, "col": 12},
 "found": {"field": "fromm"}, "expected": {"fields": ["handoff", "from", "to", "fields"]},
 "fix": {"start_byte": 810, "end_byte": 815, "text": "from"}}
```

`fix` is a byte-span replacement you can apply literally.

## A complete program

```
lang 1
program gate

opaque type SeatId = Text(pat: "^[a-z][a-z0-9-]*$");

enum Request {
  Handoff { handoff: Text, from: SeatId, to: SeatId },
}

const allowed: List<SeatId> = [SeatId("ml-research")];

rule sender_ok(from: SeatId): Bool = contains(allowed, from);

export rule decide(r: Request): Verdict =
  match r {
    Handoff { handoff, from, to } =>
      if not (sender_ok(from)) then
        Deny { reasons: [Reason {
          clause: "handoff-from",
          text: "seat {from} may not send handoff {handoff}",
          evidence: ["{from}"],
        }] }
      else Allow,
  };
```
