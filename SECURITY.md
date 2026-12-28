# Security policy

## Supported versions

`clause` is pre-1.0. Fixes land on `main` (currently 0.1.x); no other branch is
maintained.

## Reporting a vulnerability

Please do not open a public issue. Use GitHub's private vulnerability reporting
for this repository:

<https://github.com/datamathcode/clause/security/advisories/new>

or email <david@datamathcode.dev>. Include what you ran, what happened, and what
you expected.

## Scope

In scope is anything that breaks a guarantee the spec makes:

- a program that checks cleanly but fails, loops, or is not deterministic at
  evaluation time
- a request JSON that decodes despite a type error, an unknown field, an unknown
  variant, or an unsatisfied refinement
- a diagnostic whose `fix` does not apply cleanly to the span it names
- a `clause` command that executes code or reads or writes files it should not

Out of scope: resource consumption on pathological inputs, vulnerabilities in
third-party software, and anything that requires write access to the caller's
machine.
