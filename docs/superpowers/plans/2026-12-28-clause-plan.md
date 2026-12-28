# clause — implementation plan (v0.1)

Spec: `docs/superpowers/specs/2026-12-28-clause-design.md`
Scope: section 2 goals 1–5. Everything in section 10 is out of scope.

Toolchain: Python >= 3.11, stdlib only, `unittest`, `pyproject.toml` with hatchling,
`src/` layout, package `clause`, distribution `clause-lang`, CLI `clause`.

| # | step | file | done when |
|---|---|---|---|
| 1 | diagnostics: span, `diag/v1` object, text rendering, ordering, cap | `src/clause/diag.py` | a diagnostic serialises with only its present fields; `render_text` draws the caret line |
| 2 | lexer: tokens, byte/line spans, strings with interpolation parts, `///` docs | `src/clause/lexer.py` | `lang 1` header rejected with `E1002` for any other number |
| 3 | AST + recursive-descent parser per §5.3 | `src/clause/ast.py`, `src/clause/parser.py` | the example round-trips to an AST; `a < b < c` is `E1004` |
| 4 | types: type objects, refinements, assignability (T1, T2), refinement check | `src/clause/types.py` | `Refined(Text, pat) <: Text`; `Named` never equals `Text` |
| 5 | checker: decls, scopes (T7), constructors, exhaustiveness (E4001), brands (T3), `decide` signature (E3008), acyclicity (E5001/E5002) | `src/clause/check.py` | all type-level tests pass |
| 6 | evaluator: values, patterns, builtins, consts, `decide` → verdict JSON | `src/clause/eval.py` | example returns allow / deny / needs_approval |
| 7 | JSON boundary decoder (D1xxx) | `src/clause/decode.py` | unknown field and bad refinement are D1xxx with a JSON path |
| 8 | CLI: `check`, `version`, exit codes 0/1/2/3, `--format` | `src/clause/cli.py` | CLI tests pass |
| 9 | example: `examples/has-sop-001.clause` + three request fixtures | `examples/` | exits 0, 1 and 2 |
| 10 | repo surface: README, AGENTS.md, LICENSE, `pyproject.toml`, CI workflow | root | `python -m unittest discover -s tests` green on 3.11–3.13 in CI |

## Risks

- The prelude is parsed by the same parser as user programs (§7), so a prelude bug is a
  startup failure. Test it first.
- Brand literals are checked during type checking by evaluating a literal; a brand
  constructed from a non-literal must not silently pass (`E3006`, `try`).
- `List<Reason>(nonempty)` is the only prelude refinement that matters; `Deny { reasons:
  [] }` must be a compile error (`E3007`).
