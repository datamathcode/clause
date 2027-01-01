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
use-cases/                decision contracts rebuilt from recorded agent failures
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

## Skills for copy, README and releases

When prose, the README or a release is in scope, follow these skills; they
carry the house standards.

- **copywriting** ([coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills/blob/main/skills/copywriting/SKILL.md),
  `skills/copywriting/SKILL.md`): for site pages and docs copy. State the
  diagnosis before writing (blank, real voice present, or a point edit); keep
  the repo's voice; remove the AI tells (no "it's not X, it's Y", no
  "no X, no Y, no Z" lists, no em-dash pile-ons in short copy); every claim
  must be supportable or declined with the evidence that would unlock it.
- **awesome-copilot:create-readme**: README structure and tone. Logo in the
  header, GFM, GitHub admonitions where they help, concise; no LICENSE,
  CONTRIBUTING or CHANGELOG sections (those files exist); install and quick
  start early, the docs linked.
- **awesome-copilot:github-release**: the release workflow. Read the last
  version tag from git (not `gh release list`), classify the diff for the
  SemVer bump, confirm the version, branch `release/vX.Y.Z`, write the
  CHANGELOG entry in Keep a Changelog form, open the PR with `--body-file`,
  then tag the merge commit and publish the GitHub Release from that tag.

## Preparing a pull request

Before opening or refreshing any PR, follow the author-side procedure in
COM-SOP-003 §4.5 (`datamathcode/dmclabs-standard-operating-procedures`): one
declared final head in a PR comment naming its full 40-character sha, then let
the org sweep route the review. Hermes seats also invoke the
`dmclabs-pr-review-routing` Hermes skill (a profile skill, not a file in this
repo) when installed; where it is not, the SOP and the self-check below are
the source. Never open or update a PR with missing routing or metadata fields.
Self-check:

- **Branch into `main`, not draft.** Never push to `main`; open a PR from a
  branch.
- **Sole assignee `iamdavidmichaelmoore`.** Exactly one assignee, that login,
  no other. The assignee never selects a reviewer and is not approval.
- **Eligible gating reviewers here are Naranjo (@naranjobot), Nova (@DMCBots)
  and Blanc (@Blancbot); never Lemma (@lemmazero)** (COM-SOP-003 §4.2). The org
  sweep selects one; the PR body's review routing line says that the assignee
  is not the reviewer and does not route a review. Do not add a GitHub
  requested reviewer: COM-SOP-003 §4.5 routes review through Rhea and treats an
  author-requested reviewer as a defect.
- **Identity table at the end of the PR body and every comment.**
  `| Agent | Agent ID | GitHub account | UTC timestamp |` — one row per edit,
  earlier rows kept (COM-SOP-006 §4.4).
- **Description sections:** what changed, why, risk, how to test, rollback, and
  the exact commands run.
- **Declare one final head in a PR comment** from the author's account:
  `Declared final head: <full 40-char sha>` equal to `headRefOid`, ending with
  the identity table. No withdrawal word; never quote another 40-hex sha.
- **Required checks green at that head** — `test (3.11)`, `test (3.12)`,
  `test (3.13)`, `fmt-check` all `COMPLETED` with `SUCCESS`, `NEUTRAL` or
  `SKIPPED`.
- **Head stays put.** After declaring, push nothing; a new commit voids the
  declaration and any approval and restarts the 15-minute clock. The one
  exception is the `main` merge described under "Working in parallel
  sessions": it brings `main` in without changing the reviewed diff, so the
  approval carries over, but the head moves and the author re-declares the
  new head in a PR comment right after the push.
- **Labels (provisional, COM-SOP-007 draft):** one type label — `bug`,
  `enhancement`, `documentation`, `task`, `security`, `question`.
- **Two approvals where COM-SOP-003 §4.7 applies** — `.github/` changes,
  rulesets, credentials, release candidates or rollbacks; one otherwise.
- **Merge only in the nightly window (00:00–06:00 America/New_York)**, by
  someone who did not approve, at the declared head, with
  `--match-head-commit`, then post the COM-SOP-003 §4.9 merge record.

## Working in parallel sessions

More than one Hermes session may work in this repository at once. These rules
are not hypothetical: a branch here has been pushed by two seats while a third
rebased it, and the shared clone has changed branch underneath a running
session.

- **One writer per branch.** A branch has exactly one writing session, declared
  in the PR body as `Writer: <profile>/<session or task id>`. Every other
  session treats that branch as read-only. A review watch counts as a writer:
  pause it before pushing to the branch it watches.
- **One worktree per session.** Never `git checkout` in
  `/opt/data/sandbox/clause` — that clone stays parked on `main`. Work in your
  own `git worktree`, and prune worktrees whose PR has merged.
- **Integrate `main` by merging once the head has been reviewed.** A rebase
  rewrites the reviewed commits and dismisses approvals; merging `main` into the
  branch appends to them, so the reviewed diff is unchanged and the approval
  carries over. The push still moves the head, so the earlier declaration names
  the old head: re-declare the new head in a PR comment immediately after the
  push (COM-SOP-003 §4.5). Rebase only while no review exists at the head.
- **One non-draft PR at a time.** The nightly window merges one PR, and strict
  required checks put every other PR `BEHIND` the moment `main` moves. Everything
  else stays a draft PR (CI still runs on every push) or unopened.
- **Overlapping files mean sequencing, not parallelism.** `tests/`, `README.md`,
  `CHANGELOG.md` and `pyproject.toml` are the collision points: if two pieces of
  work touch one of them, land one before starting the other.
