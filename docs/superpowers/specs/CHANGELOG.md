# clause design spec — changelog

Notable changes to the clause design specification
(`docs/superpowers/specs/2026-12-28-clause-design.md`).

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
this document follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html):

- **MAJOR** — a rule is removed or redefined so that a program or tool compliant with
  the previous version is no longer compliant.
- **MINOR** — a rule, section, grammar construct, builtin, effect or diagnostic code
  is added.
- **PATCH** — wording, examples or links change without altering an obligation.

The version lives in the spec's header (`Version:`). It is not the `lang` header:
`lang` versions the grammar a clause program declares.

## [1.0.0] — 2026-12-31

First versioned issue of the design: the 2026-12-28 approved text with the
spec–code drift reconciled.

### Added

- Identifier naming rule enforced: `E2008` for a name that is not `lower_snake`
  (values, functions, fields) or `UpperCamel` (types, constructors); a non-ASCII
  character is a lexical error (`E1001`). A leading `_` marks an unused value.
- `diags/v1` envelope for the diagnostic stream: `total`, `truncated` and the
  `diagnostics` array; the cap of 10 diagnostics per file and 50 per run is applied.
- Code map completed with `E1005`, `E3011`, `E3012`, `E3013`, `E3014`, and `E2008`.
- `E3013` listed as carrying a `fix` (also in the `errors/v1` registry).
- Document versioning (spec §9): the `Version:` header and this changelog.

### Changed

- Spec §2 goal 3 and §8 say adjudication reasons are the prelude's `Reason` record
  (`clause`, `text`, `evidence`), not `diag/v1` objects.
- Spec §11 open questions updated: the grammar-ambiguity claim is measured, and the
  naming question is recorded.

[1.0.0]: https://github.com/datamathcode/clause/blob/main/docs/superpowers/specs/2026-12-28-clause-design.md
