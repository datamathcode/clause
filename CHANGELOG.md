# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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

[0.1.0]: https://github.com/datamathcode/clause/releases/tag/v0.1.0
