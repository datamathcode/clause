# clause language reference (`lang 2`)

A clause program is one file. It has no imports, no loops, no mutation, no
exceptions, no `null`, and no I/O. It exports exactly one rule:

```
export rule decide(r: <RequestType>): Verdict
```

With `lang 2` a rule may add an effect row after the return type —
`export rule decide(r: Request): Verdict [approval] = …` (see **Effect rows**).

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

The prelude names are **reserved**: a program may not declare its own `Reason`,
`Verdict`, `Allow`, `NeedsApproval` or `Deny` (E2006). `Bool`, `Int`, `Text`,
`List` and `Option` are built-in type names and cannot be declared either.

## File shape

```
lang 2
program my_program

// declarations follow
```

`lang` is the grammar version: `1` is the original grammar, `2` adds effect
rows. `program` takes a lower_snake name — letters, digits and underscores. A
hyphen does not parse: `program seat-gate` is an error, write `program seat_gate`.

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

## Decoding the request

The request JSON is decoded into the type of `decide`'s parameter:

| declared type | the JSON that decodes into it |
|---|---|
| `Bool`, `Int`, `Text` | `true`, `1`, `"x"` |
| `List<T>` | an array; every item decodes as `T` |
| `Option<T>` | `null` is `None`; any other value decodes as `T` and is wrapped in `Some { value: … }` |
| a `record R` | an object with exactly `R`'s fields — missing is `D1001`, unknown is `D1003` |
| an `enum E` | an object whose `"kind"` string names the variant (`D1001` if `kind` is missing, `D1005` if unknown); the variant's fields sit beside `kind` |
| a brand `B` | its base type, then the brand's refinement (`D1004` if it fails) |

So `{"seat": "cody"}` decodes into `record Request { seat: Text }`. It does not
decode into an `enum` — an enum needs `"kind"` in the object.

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
| `try Brand(e)` | a checked brand: `Option<Brand>` |
| `==` `!=` `<` `<=` `>` `>=` | comparisons; they do not chain (`a < b < c` is an error); `==` compares values structurally |
| `and` `or` `not`, `+` `-` | Bool, and Int arithmetic |

A lambda is written `|x| expr` and is valid only as the 2nd argument of `all`,
`any`, `find`, `filter` or `map`. It is not a value: it cannot be stored, passed
elsewhere or returned.

Not in the language, whatever another language taught the writer: there is no
pipe operator (`|>`), no method-call syntax, no anonymous or structural record
type — a type is a declared name, so write `record Point { x: Int }` and use
`Point` — and a rule always has a parameter list, `rule f(x: T): R = …`, never
`rule f: R = …`. A variant is not a type either: `Request.Handoff` is not a
type — take `Request` and `match` on `Handoff`. No field has a default value
(`x: Int = 0` is not a field declaration); every field is passed at every
construction. `match` takes an enum, `Option` or `Bool` — never a `Text` or an
`Int`, and a literal is not a pattern: compare those with `if`. `let` exists
only inside a block (`{ let x: T = e; …; body }`), never in expression position,
and a lambda parameter takes no type (`|x| expr`). A brand is not its base: a
`Text` value cannot be used where `SeatId` is expected — write the brand at a
literal (`SeatId("ml-research")`) or use `try SeatId(e)`.

Assignment does not build a value: a construction names its fields with a
colon, `Pair { a: 1 }`, and `=` appears only in `let` and `const`. Every
declaration ends with `;`, the last one in the file included — a missing one
before the next `rule` is `E1001`. Comments are `//` to the end of the line;
there are no `/* */` comments. There are no tuple types: a type is one declared
name, so two values travel in a `record`. There is no list concatenation
operator, no `++`, and no `?`.

Patterns: `_` (anything), a lower_snake name (a binding), `true` / `false`, or
`Variant { field, other: sub }` — naming the variant's fields, with punning
(`Handoff { from, to }` binds `from` and `to`). A unit variant is written bare.
An `UpperCamel` name in pattern position must be a variant of the scrutinee; it
is never a binding. A pattern names **every** field of the variant: a partial
pattern is an error (`E2005`), not a partial match.

Builtins:

```
len(xs)                       -> Int     List<T>, or Text: number of code points
contains(xs, x)               -> Bool
all(xs, |x| …)                -> Bool
any(xs, |x| …)                -> Bool
find(xs, |x| …)               -> Option<T>
filter(xs, |x| …)             -> List<T>
map(xs, |x| …)                -> List<U>
starts_with(text, prefix)     -> Bool
ends_with(text, suffix)       -> Bool
```

## Effect rows (`lang 2`)

The only effect is `approval`. The row goes in square brackets after the return
type, before `=`:

```
lang 2
program demo

record Request { reviewed: Bool }

rule escalate(r: Request): Verdict [approval] =
  NeedsApproval { reason: Reason {
    clause: "needs-review",
    text: "this change awaits review",
    evidence: [],
  } };

export rule decide(r: Request): Verdict [approval] =
  if r.reviewed then Allow else escalate(r);
```

- Constructing `NeedsApproval` requires the `approval` row (E3013), and so does
  calling a rule that declares it.
- The row is a static capability, not an operation: no I/O, clock or randomness.
- A `lang 1` file cannot use an effect row (E1005); an unknown effect is E3014.
- `clause migrate FILE --to 2` bumps the header and adds the rows the rules need.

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
- A rule that returns `NeedsApproval` — or calls a rule that does — needs the
  `[approval]` row.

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
