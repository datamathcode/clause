# AGENTS.md

Guidance for agents working in this repository.

## What this is

`clause` is a small, total, deterministic language for contracts that decide.
A program exports one rule, `decide(req: T): Verdict`, and its request JSON is
decoded at the boundary, typed, and evaluated with no I/O, no clock and no
randomness.

## Layout

```
docs/superpowers/specs/   the design: grammar, type rules, diag/v1
docs/superpowers/plans/   the v0.1 build plan
src/clause/               lexer, parser, checker, decoder, evaluator, CLI
examples/                 the HAS-SOP-001 program and request fixtures
tests/                    stdlib unittest
```

## Commands

```
python3 -m unittest discover -s tests -v          # all tests
PYTHONPATH=src python3 -m clause.cli check examples/has-sop-001.clause \
    examples/request-allow.json                  # exit 0
```

CI runs the same tests on Python 3.11–3.13.

## Rules of the road

- **The spec is the contract.** If behaviour and the spec disagree, fix the code
  or change the spec in the same commit; never leave them apart.
- **Diagnostic `id` and structured fields are the API; `text` is not.** Tests
  assert on `id`, `found`, `expected`, `fix` — not on prose.
- **No new dependency.** Stdlib only, on purpose.
- **Codes are append-only.** Never reuse or renumber an `E`/`W`/`D` code.
- **No new builtin without a spec change.** The builtin catalogue is closed.
- **`lang` is the grammar version.** A grammar change bumps `lang` and the
  compiler's `SUPPORTED_LANG`.
- **Totality is not negotiable.** No exit, no throw, no unbounded loop, no
  non-exhaustive match may enter the language.
