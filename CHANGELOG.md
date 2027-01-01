# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-31

### Added

- `docs/superpowers/specs/CHANGELOG.md` and a `Version:` header on the design
  spec (now 1.0.0), pinned together by `tests/test_spec_version.py`.
- `E2008` for identifier naming (`lower_snake` for programs, rules, constants,
  fields, parameters and bindings; `UpperCamel` for types and enum variants);
  identifiers are ASCII-only in the lexer.
- A docs site at `/docs/` (seven pages, a search index and `llms.txt`) built by
  `scripts/build_docs.py` from `site/docs/*.md`, with the builtin and
  diagnostic tables emitted from `clause.reference`.
- `use-cases/agent-tool-authorization/SPEC.md`, the agent tool authorization
  product spec, with its fixtures.
- AGENTS.md: working-in-parallel-sessions rules, and the copywriting,
  create-readme and github-release skills recorded for future copy, README and
  release work.
- The authoring harness: `eval/suite.py` runs a task set in a `clause` arm and
  a Python arm and grades by executing each program against fixtures;
  `eval/repair.py` holds the repair protocol (one unified-diff attempt, then
  full rewrites); `eval/models.json` fingerprints every model. 18 tasks in
  `eval/tasks/manifest.json` (3 smoke, 2 core, 3 stretch, 10 frontier),
  including slices of `has-sop-001`.
- `use-cases/spend-approval/` (P4, the escalation-payload case) and the
  research notes `research/agentic-programming-languages/AUTHORING.md` and
  `ESCALATION.md`.

### Changed

- The nearest-name suggestion for an unknown field now uses edit distance
  (within two edits, and strictly closer than every other candidate) instead of
  a length-biased similarity ratio; `tests/test_fix.py` covers it.
- `eval/suite.py` defaults: `--repair full` and `--max-tokens 32000`.
- `eval/RESULTS.md` is rewritten around the six measurements (the 199-line
  per-model gradient, the length lever, decomposition, the paired repair
  protocol, the compact-instruction refutation and the fingerprint check);
  five earlier claims are withdrawn there with the numbers that retired them.
- Diagnostics on stderr are a `diags/v1` envelope (`schema`, `total`,
  `truncated`, `diagnostics`), capped at 10 per file and 50 per run, and
  `clause check --format text` says how many were not shown.
- `fix/v1` `remaining` lists every remaining diagnostic, not the capped stream.
- `E3013` (`lang` header migration) is marked fixable.
- `site/index.html` links the docs and the PyPI package; the README and the
  landing page copy were rewritten to the house standards.

### Removed

- `site/use-cases.html` and its nav fanout from `main` (kept on the
  `site/use-cases` branch for rework).

## [0.1.1] - 2026-12-31

Patch release: the 0.1.0 artifacts are already on PyPI and cannot be re-uploaded,
so the first publishable build after the packaging work ships under a new version.

### Added

- `use-cases/` — three decision contracts rebuilt from recorded agent failures
  (tool authorization, destructive-action gate, human oversight), with an
  evidence file and manifest-driven tests.
- `eval/perturb.py` — the evidence-under-perturbation instrument (neutral edits
  must move no proven verdict; meaningful edits must be visible to `diff`), with
  its published results.
- Research notes: the four frontier gaps (`research/.../GAPS.md`), the frontier
  measurements (`eval/RESULTS.md`), and the length question (`research/.../LENGTH.md`).
- `.github/workflows/publish.yml` — PyPI Trusted Publishing on `v*.*.*` tags and
  manual dispatch, with the publish action pinned.

### Changed

- `len(xs)` accepts `Text` as well as `List<T>`; a `Text` brand is still a brand.
- The eval suite's default completion budget is 32k tokens (was 16k), because 16k
  truncated long programs mid-write and measured the cap rather than the language.
- The language reference pre-empts the constructs models guess from other
  languages: pipe operators, anonymous record types, `rule f: R`, qualified
  variant types, default field values, literal patterns, `let` outside a block,
  and annotated lambda parameters.

### Fixed

- `E2041` on a whole-record destructuring of `Option<T>` now suggests
  `Some { value: x }`.
- Parser messages name those constructs instead of reporting a bare
  "unexpected token": a variant is not a type, a field has no default value, a
  literal is not a pattern, `let` is only inside a block, a lambda parameter
  takes no type.
- `test_packaging` asserts the publish action's exact 40-hex pin with a trailing
  boundary.

## [0.1.0] - 2026-12-29

First public release.

### Added

- The clause language (`lang 1`): a small, total, deterministic language for
  contracts that decide — a typed `Request` goes in, a `Verdict` comes out with
  the clause that fired. Nominal records and enums; branded (`opaque type`)
  values checked at compile time; refinements from the closed catalogue `pat`,
  `min`, `max`, `nonempty`; exhaustive `match`; no loops, no recursion, no
  `null`, no runtime failure.
- `lang 2` effect rows: `rule f(x: T): R [approval] = …` declares the
  `approval` capability a rule needs to return `NeedsApproval`; callers inherit
  the row (E3013), an unknown effect is E3014, and a `lang 1` file rejects an
  effect row (E1005).
- Typed holes: `_` in expression position, reported with its goal type
  (E3011, E3012); `clause holes FILE [--json]` lists them (`holes/v1`) and
  `clause fill FILE HOLE EXPR` fills one in and re-checks.
- The CLI: `clause check FILE [REQUEST.json] [--fix [--dry-run]]`,
  `clause fmt FILE [--check] [--in-place]`, `clause diff FILE1 FILE2`,
  `clause reference [--json]`, `clause errors [--json]`, `clause holes`,
  `clause fill`, `clause migrate FILE [--to 2]`, `clause version`, and
  `clause mcp`.
- Diagnostics as data: `diag/v1` objects on stderr (39 codes: 30 `E` errors,
  2 `W` warnings, 7 `D` decode) with an exact span, `found`/`expected`, one
  diagnostic per defect (no cascades), and a
  machine-applicable byte-span `fix` where the checker can compute one;
  `clause check --fix` applies them until the program is clean.
- Verdicts as proof: `verdict/v1` output with the reasons and a `proof` block
  (`contract`, `lang`, `contract_sha256`, `request_sha256`, `checker`), plus
  one canonical printed form (`clause fmt`, idempotent) so hashes are stable
  across formatting.
- `clause reference --json` (`reference/v1`, ~5.2 KB, under the 6,000-character
  budget) and `clause errors --json` (`errors/v1`): the language emitted from
  the compiler, guarded by tests against drift.
- `clause mcp` / `clause-mcp`: an MCP stdio server (newline-delimited JSON-RPC
  2.0, stdlib only) exposing `clause_check`, `clause_fmt`, `clause_diff`,
  `clause_reference`, `clause_errors`, `clause_holes`, `clause_fill` and
  `clause_migrate`.
- The eval: the HAS-SOP-001 authoring eval (`clause` vs Python on the same 25
  fixtures, with repair-turn and token accounting), a defect-detection
  benchmark (16 injected semantic defects), and a tiered multi-task suite
  (8 tasks in the tiers smoke, core, stretch, frontier) with `eval/suite.py`
  (`pass@1`, per tier) and a generated `eval/dashboard.py` page.
- Research notes in `research/agentic-programming-languages/`: the survey of
  the field (`REPORT.md`), the benchmark survey (`BENCHMARKS.md`), and the
  first-try gap analysis (`FIRST-TRY-GAP.md`).
- Documentation: the design spec, the v0.1 build plan, the README, light/dark
  logo assets, a code of conduct and a security policy; the landing page at
  https://clause.datamathcode.dev.
- CI: GitHub Actions running the 180-test unittest suite on Python 3.11, 3.12
  and 3.13, plus a `fmt-check` job over the canonical example copies.

[0.2.0]: https://github.com/datamathcode/clause/compare/v0.1.1...v0.2.0
[0.1.0]: https://github.com/datamathcode/clause/releases/tag/v0.1.0
