# clause — design

Date: 2026-12-28
Version: 1.0.0
Status: approved direction (David, 2026-12-28: "Write the spec file and create a repo
under datamathcode on GitHub, public. We'll develop in public. Then proceed with building it.")
Origin: the step-2 design deferred by `dmc-contracts` §3 ("A programming language, a
grammar, or a parser" was a non-goal of v0.1).
Version history: `docs/superpowers/specs/CHANGELOG.md`.

## 1. Intent

A small, total, deterministic language whose first authors are AI agents and whose
first job is a governance contract that returns a verdict.

Three readers, and the language owes each one something specific:

| reader | what they do | what the language owes them |
|---|---|---|
| agent | writes the program, then reads an error and edits | every defect localised to one span, with a machine-applicable fix |
| evaluator | runs it with no model, no clock, no network | totality and determinism as type-level properties |
| auditor | reads what was decided | one canonical printed form, and a verdict that names the rule that fired |

Every rule below is justified by one of those rows, not by taste.

## 2. Goals

1. A syntax with no optional-meaning punctuation and no indentation significance.
2. A type system that is decidable without a solver, local in its errors, and
   structurally incapable of expressing a nondeterministic or partial program.
3. One diagnostic object (`diag/v1`) for compile errors and boundary-decode errors,
   and one reason shape for adjudication reasons — the prelude's `Reason` record
   (`clause`, `text`, `evidence`).
4. A reference implementation that is stdlib-only Python: lexer, parser, checker,
   JSON boundary decoder, evaluator, CLI.
5. An example program that encodes the `dmc-contracts` handoff rules and returns
   the same verdict shape.

## 3. Non-goals (v0.1)

- Scripting, I/O, loops, networking, concurrency.
- A package or module system. One file is one program.
- An LSP (see §9). `lang 1` and `lang 2` are checked; `clause migrate` rewrites the
  header. The canonical printer (`clause fmt`) and semantic comparison
  (`clause diff`) are implemented — see §7.
- Any evaluation against a model, an LLM, or a clock.

## 4. Anti-goals (a failure even if the code works)

- A construct with two readings.
- A type that a reader has to hold in their head across a file to check.
- A diagnostic that makes an agent guess which of two errors caused the other.
- A verdict that does not name the clause that fired.
- A grammar that changes without the header saying so.

## 5. Syntax

### 5.1 Laws

1. **One keyword opens every declaration and statement.** `type`, `record`, `enum`,
   `const`, `rule`, `let`, plus `if` / `match` / `try`. The parser is LL(1) after the
   first token; nothing is context-sensitive.
2. **Braces, never indentation.** Whitespace and newlines are insignificant. There is
   no dedent error class.
3. **Tolerance is listed, not guessed.** The parser accepts a trailing comma in
   any list, a trailing `;` after a block's last expression, a match arm whose
   body ends with `}` without a comma, CRLF, and a BOM — and is strict everywhere
   else. The canonical printer drops the first two.
4. **Every conditional is closed.** `if` has an `else`; `match` must be exhaustive.
   There is no truthy value and no statement whose missing else-arm is the bug.
5. **One canonical printed form.** The canonical printer (`clause fmt`) inserts
   parentheses around every nested operator, so precedence is never something a
   reader reconstructs. It is idempotent: `fmt(fmt(x)) == fmt(x)`, and it drops the
   trailing comma and trailing `;` that law 3 tolerates.
6. **`//` only; no block comments.** `///` attaches to the declaration below it and
   is reserved for export into the audit document.

Identifiers are ASCII: `lower_snake` for values, functions and fields; `UpperCamel`
for types and constructors; a leading `_` marks a value that is deliberately unused.
A name that breaks the rule is `E2008`; a non-ASCII character is a lexical error
(`E1001`).

### 5.2 File structure

```
file     := "lang" INT "program" IDENT decl* EOF
decl     := type_decl | record_decl | enum_decl | const_decl | rule_decl
```

One file is one program. There are no imports; the prelude (§8) is implicit.
The `lang` header is the grammar version and is the first token of the file.

### 5.3 Grammar

```
type_decl   := ["opaque"] "type" IDENT "=" type ";"
record_decl := "record" IDENT "{" [field ("," field)* [","]] "}"
enum_decl   := "enum" IDENT "{" [variant ("," variant)* [","]] "}"
const_decl  := "const" IDENT ":" type "=" expr ";"
rule_decl   := ["export"] "rule" IDENT "(" [param ("," param)* [","]] ")"
               ":" type ["[" effect ("," effect)* [","] "]"] "=" expr ";"   // row needs lang 2

field   := IDENT ":" type
variant := IDENT ["{" [field ("," field)* [","]] "}"]
param   := IDENT ":" type

type    := IDENT ["<" type ("," type)* ">"] { "(" refine_arg ("," refine_arg)* [","] ")" }
refine_arg := IDENT [":" literal]

expr    := "if" expr "then" expr "else" expr
         | "match" expr "{" arm ("," arm)* [","] "}"
         | "{" let_stmt* expr "}"
         | or
or      := and ("or" and)*
and     := unary ("and" unary)*
unary   := "not" unary | cmp
cmp     := add (("==" | "!=" | "<" | "<=" | ">" | ">=") add)?     // non-associative
add     := neg (("+" | "-") neg)*
neg     := "-" neg | postfix
postfix := atom ("." IDENT)*

let_stmt := "let" IDENT [":" type] "=" expr ";"

atom    := literal
         | "[" [expr ("," expr)* [","]] "]"
         | "(" expr ")"
         | "try" IDENT "(" expr ")"
         | "|" IDENT ("," IDENT)* "|" expr
         | IDENT "{" [init ("," init)* [","]] "}"
         | IDENT "(" [expr ("," expr)* [","]] ")"
         | IDENT          // "_" in expression position is a typed hole (§7)

init    := IDENT ":" expr
arm     := pattern "=>" expr
pattern := "_" | "true" | "false" | IDENT
         | IDENT "{" [pid ("," pid)* [","]] "}"
pid     := IDENT [":" pattern]
literal := INT | STRING | "true" | "false"
```

Precedence, loosest first: `if`/`match`/block, `or`, `and`, `not`, comparisons,
`+ -`, `.field`, atoms. Comparisons do not chain: `a < b < c` is a syntax error
(`E1004`), not a guess.

`STRING` is double-quoted, with `\" \\ \n \t \{` escapes. `{expr}` inside a string is
interpolation; it is the one place a brand widens to `Text` (T2).

**Effect rows (lang 2).** A rule declaration may carry an effect row after its
return type: `rule sender_ok(from: SeatId): Bool [approval] = …`. The effects are a
closed set with exactly one member — `approval`, the right to return
`NeedsApproval`. A rule without `approval` in its row may not construct
`NeedsApproval`, and calling a rule that has it requires it in the caller's row
(`E3013`, with a `fix` that appends `[approval]` to the rule). An unknown effect is
`E3014`; an effect row in a `lang 1` file is `E1005`. An effect is a capability, not
an operation — nothing was added that reads a clock, the environment, a file or the
network.

### 5.4 Construction and patterns never bind positionally

A variant's fields are named. Construction is `Variant { field: expr }` and matching
is `Variant { field: pattern }`; both allow punning (`Handoff { from, to }`). There is
no positional constructor or pattern form, so swapping two same-typed fields cannot
compile into a silent bug. Unit variants (`Allow`, `None`) are written bare.

A bare identifier in pattern position is a unit variant if the scrutinee's type has
one by that name. An `UpperCamel` name that is **not** a variant of the scrutinee is
an error (`E2007`) — never a binding — so a mistyped variant cannot pass as a
variable. A `lower_snake` name binds, and binding a constructor's name is an error
(`E2006`), so the two readings never collide in a valid program.

A constructor literal is not a valid `match` scrutinee without parentheses
(`match r {` would otherwise be read as `r { … }`); write `match (Some { … }) {`.

Match arms are separated by commas; the comma may be omitted after an arm whose
body ends with `}`. Any other missing comma is a syntax error that names the
separator (`expected `,` between match arms`).

## 6. Type system

Types: `Bool`, `Int`, `Text`, `List<T>`, `Option<T>`, `record`, `enum`, and an opaque
brand (`opaque type X = Base(…)`). Built-in parametric types are `List` and `Option`;
there are no user generics.

| id | rule | what it prevents |
|---|---|---|
| T1 | `record` and `enum` are **nominal**. Two records with identical fields are different types. | swapping a `HandoffSpec` for a `Seat` |
| T2 | **No implicit conversion**, with two exceptions and no others: (a) refinement forgetting — a value of `Text(pat: …)` or `List<T>(nonempty)` may be used where `Text` / `List<T>` is expected; (b) `{x}` interpolation accepts any displayable value and yields `Text`. A **brand never forgets**. | `Int`→`Text` coercion; losing the proof that a name is a valid `SeatId` |
| T3 | **Brands**: `opaque type SeatId = Text(pat: "^[a-z][a-z0-9-]*$")`. `SeatId("ml-research")` is checked at compile time (literal argument only); `try SeatId(e)` returns `Option<SeatId>` and checks at run time. | `SeatId` and `HandoffId` are both strings and must not be interchangeable |
| T4 | **Total**: no `null`, no exceptions, no `panic`. Absence is `Option<T>`. `match` is exhaustive. No user recursion; the rule call graph is acyclic; types may not be recursive. | the evaluator never dies mid-contract |
| T5 | **Deterministic by construction**: no effectful primitive exists — no clock, env, I/O, randomness. An effect row (lang 2) can only grant `approval`, the right to return `NeedsApproval` — a capability, never an operation. No map type: only order-bearing collections. No floats. | same contract + same request = same verdict on every seat |
| T6 | **Local typing**: every signature is written. `let` inference is bottom-up and monomorphic. Function types occur only in builtin signatures; a lambda may only be a builtin argument and cannot escape. | solver-style "expected X because somewhere far away Y" errors |
| T7 | **No shadowing**: a name is bound once on a scope chain. An unused `let` is a warning. | losing track of which `from` is which |
| T8 | **Refinements come from a closed catalogue**: `pat` on `Text`, `min`/`max` on `Int`, `nonempty` on `List`. There are no user predicates. | undecidable checks and vague errors |
| T9 | Constraints that matter are types: the prelude's `Deny { reasons: List<Reason>(nonempty) }`. | "a deny must name a reason" stops being a convention |

A refinement is satisfied only by (a) a literal that validates at compile time,
(b) a value decoded at the JSON boundary, or (c) the brand constructor under `try`.
There is no cast.

**Checking** is bidirectional with no unification variables: synthesis upward from
atoms, checking downward from declared types. Every type error is therefore
`expected T, found U` where `expected` carries the span it came from.

## 7. Prelude, entry point, CLI

The prelude is written in the language itself and parsed with it:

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

The builtin catalogue is closed; adding an entry is a spec change (§10). `all`,
`any`, `find`, `filter` and `map` take a one-argument lambda that may not escape
(T6). `len` of a `Text` is its number of Unicode code points — the same measure
the `pat` refinement matches against.

```
len(xs: List<T> | Text) -> Int
contains(xs: List<T>, x: T) -> Bool
all(xs: List<T>, |x| Bool) -> Bool
any(xs: List<T>, |x| Bool) -> Bool
find(xs: List<T>, |x| Bool) -> Option<T>
filter(xs: List<T>, |x| Bool) -> List<T>
map(xs: List<T>, |x| U) -> List<U>
starts_with(text: Text, prefix: Text) -> Bool
ends_with(text: Text, suffix: Text) -> Bool
```

A program must export exactly one rule:

```
export rule decide(req: <T>): Verdict
```

`<T>` is any decodable type (record, enum, primitive, `List`, `Option`, brand). The
request JSON is decoded at the boundary: an enum decodes from an object whose
`kind` names a variant, a record from an object of its fields, and a brand from its
base followed by a refinement check. Unknown fields are an error: a typo must not pass.

CLI:

```
clause check FILE [REQUEST.json] [--format json|text] [--fix [--dry-run]]
clause fmt FILE [--check] [--in-place]
clause diff FILE1 FILE2
clause reference [--json]
clause errors [--json]
clause holes FILE [--json]
clause fill FILE HOLE EXPR
clause migrate FILE [--to 2]
clause mcp
clause version
```

`clause fmt` prints the canonical form of a program. `--check` exits 1 if the file
is not canonical (0 otherwise, 3 on a parse error); `--in-place` rewrites it.
`clause diff` reports added, removed and changed declarations between two programs
by canonical form, so reformatting is never a semantic change (exit 0 when identical,
1 when they differ, 3 on a parse error). `fmt` and `diff` are tooling over the same
grammar; neither changes `lang`.

`clause reference --json` emits `reference/v1`: the prelude source, builtin
signatures, the refinement catalogue, exit codes, and the diagnostic registry —
stamped with `checker` and `lang` so a consumer can tell whether the reference
matches the compiler that produced it. `clause errors --json` emits `errors/v1`,
the registry alone (`id`, `kind`, `text`, `fix`). The tables live in
`src/clause/reference.py`; a test asserts the registry is exactly the set of codes
the compiler raises and that the JSON stays under 6000 characters, so the whole
language fits in a prompt.

`clause check FILE --fix` applies the machine fixes a diagnostic carries (the
`fix` field is a byte-span replacement), re-checks and repeats until the program is
clean or no diagnostic has a fix left; `--dry-run` prints the plan as `fix/v1`
(`applied` edits, each with its diagnostic id; `rounds`; `remaining`) and writes
nothing. Overlapping fixes are applied one per round, so no edit is lost to a
shifted offset. A `fix` span covers exactly the text it replaces, never the
surrounding expression.

`_` in expression position is a typed hole. It is accepted wherever a type is
expected, and its goal is that type; where no expected type exists it is `E3011`.
A program with holes still type-checks, but cannot be evaluated: `clause check
FILE REQUEST` fails with `E3012`. `clause holes FILE [--json]` prints each hole
(`id`, `goal`, `span`, as `holes/v1`), and `clause fill FILE HOLE EXPR` puts an
expression into one, re-checks, and writes the file only if the result checks.

`clause migrate FILE [--to 2]` rewrites the `lang` header and applies the `fix` loop,
so a `lang 1` contract that returns `NeedsApproval` gets the `[approval]` effect row
its rules need.

`clause mcp` (installed as `clause-mcp` too) runs an MCP server over stdio:
newline-delimited JSON-RPC 2.0, tools `clause_check`, `clause_fmt`, `clause_diff`,
`clause_reference`, `clause_errors`, `clause_holes`, `clause_fill`,
`clause_migrate` — each the CLI verb unchanged, returning `{exit_code, stdout,
stderr}` in a text content block.

| exit | meaning |
|---|---|
| 0 | allow (or, without a request, the program checks) |
| 1 | needs_approval |
| 2 | deny |
| 3 | compile or decode error; diagnostics on stderr |

Verdict on stdout is `verdict/v1`:

```json
{
  "verdict": "deny",
  "reasons": [{"clause": "handoff-from", "text": "…", "evidence": ["…"]}],
  "proof": {
    "contract": "has_sop_001",
    "lang": 1,
    "contract_sha256": "<sha256 of the contract file>",
    "request_sha256": "<sha256 of the request file>",
    "checker": "<compiler version>"
  }
}
```

The `proof` block is what makes a verdict referable rather than merely readable:
an approval can name the contract and the request it was granted against, and a
re-check can tell whether either side changed. Hashes are of the file as given;
formatting a contract to canonical form (`clause fmt`) before hashing is what makes
two semantically identical contracts hash the same. There is no
timestamp — T5 forbids the clock, so the same inputs produce a byte-identical
verdict on every seat. `proof` is absent when no request was supplied
(`clause check FILE`), because there is nothing to attribute the run to.

## 8. Error format — `diag/v1`

One object for compile errors and decode errors. Adjudication reasons are not
`diag/v1` objects: a verdict's `reasons` are the prelude's `Reason` record
(`clause`, `text`, `evidence`).

```json
{
  "schema": "diag/v1",
  "id": "E2041",
  "severity": "error",
  "text": "unknown field `RiskClasss` on record `Change`",
  "span": { "file": "examples/has-sop-001.clause",
            "start_byte": 1121, "end_byte": 1131, "line": 41, "col": 12 },
  "found":    { "field": "RiskClasss" },
  "expected": { "fields": ["requested_by", "action", "target", "risk_class"] },
  "fix":      { "start_byte": 1121, "end_byte": 1131, "text": "risk_class" },
  "related":  [{ "span": { "file": "examples/has-sop-001.clause", "line": 12, "col": 3 },
                 "text": "`Change` declared here" }]
}
```

Rules:

- **R1 one defect per diagnostic.** Cascades are suppressed: a node whose type failed
  is poisoned and errors that depend on it are not reported.
- **R2 `id` and the structured fields are the API; `text` is not.** Tests assert on
  `id`, `found`, `expected`, never on prose.
- **R3 `fix` is present iff the repair is unambiguous**, and is a byte-span
  replacement — never an instruction in prose.
- **R4 deterministic order** (file, then start byte), capped at 10 per file and 50 per
  run. The JSON stream is a `diags/v1` envelope:
  `{"schema": "diags/v1", "total": <count before capping>, "truncated": <bool>, "diagnostics": [diag/v1, …]}`.
  A truncated text rendering names the number of diagnostics it did not show.
- **R5 byte offsets are authoritative**; line and col are derived, 1-based.
- **R6 both renderings come from the one object.** `--format json` is the default
  (the agent is the first reader); `--format text` is the human rendering.
- **R7 ASCII, no colour.** Carets, not box drawing.
- **R8 exit codes** as §7.

Code map (append-only; a code is never reused):

| range | meaning |
|---|---|
| `E1xxx` | syntax: `E1001` unexpected token, `E1002` unsupported `lang` version, `E1003` bad literal, `E1004` chained comparison, `E1005` an effect row needs `lang 2` |
| `E2xxx` | names: `E2001` unknown name, `E2002` duplicate declaration, `E2003` unknown type, `E2004` duplicate field, `E2005` missing field, `E2006` reserved name, `E2007` unknown variant, `E2008` bad identifier name, `E2041` unknown field |
| `E3xxx` | types: `E3001` mismatch, `E3002` arity, `E3004` empty list needs an expected type, `E3005` refinement rejected, `E3006` brand constructor needs a literal, `E3007` empty where `nonempty` required, `E3008` bad `decide` signature, `E3009` field access on non-record, `E3010` `try` on a non-brand, `E3011` hole needs an expected type, `E3012` cannot evaluate a program with holes, `E3013` an effect is required and not declared, `E3014` unknown effect |
| `E4xxx` | `E4001` non-exhaustive match, `E4002` match on a type that cannot be matched, `W4002` unreachable arm, `W2001` unused binding |
| `E5xxx` | `E5001` type cycle, `E5002` rule recursion |
| `D1xxx` | decode: `D1000` malformed JSON, `D1001` missing field, `D1002` wrong JSON type, `D1003` unknown field, `D1004` refinement rejected, `D1005` unknown variant, `D1006` type is not decodable |

`fix` is populated for: unknown field (`E2041`), unknown name (`E2001`), unknown type
(`E2003`), unknown variant (`E2007`), a brand constructor that needs `try`
(`E3006`, as `try ` wrapped around the call), and a missing effect (`E3013`, as
` [approval]` appended to the enclosing rule's return type).

## 9. Versioning

`lang 1` and `lang 2` are supported; any other version fails with `E1002` naming the
versions the compiler supports, never a parse error.

`lang 2` adds effect rows (§5.3). `clause migrate FILE --to 2` rewrites the header and
runs the fix loop, so a `lang 1` contract that returns `NeedsApproval` gets the
`[approval]` row its rules need. Diagnostic codes are append-only across grammar
versions.

This document carries its own semantic version (`Version:` at the top), recorded in
`docs/superpowers/specs/CHANGELOG.md`: MAJOR when a rule is removed or redefined so
that a program or tool compliant before the change is compliant no longer; MINOR when
a rule, section, grammar construct, builtin, effect or diagnostic code is added; PATCH
for wording, examples or links that change no obligation. The `lang` header is
separate: it versions the grammar a program declares.

## 10. Deferred to v0.2

doc-comment export into the
audit document · `Int` division and `Text` ordering · more builtins (each addition is a
spec change) · a shared `diag/v1` emitter in `dmc-contracts` so both implementations
print the same diagnostics.

## 11. Open questions

- Should `diag/v1` be adopted by the `dmc-contracts` JSON Schema validator too? (§10)
- The grammar-ambiguity claim is measured in `eval/RESULTS.md` and
  `research/agentic-programming-languages/FIRST-TRY-GAP.md`. Open: whether a second
  large contract changes the reading.
- Distribution naming: the repository, import name and CLI are `clause`; the PyPI
  distribution is `clause-lang`.
