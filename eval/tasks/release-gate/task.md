# The contract to implement

Implement the release gate as a program that answers one question for a request:
**allow**, **needs_approval** or **deny**. Name the program `release_gate`.

It is the gate we actually run: can this release be merged, can this build be
published, and may this change be rolled back? Every rule below exists because
the absence of it cost us something.

## Fixed contract data

Seats: `founder-ceo`, `ml-research`, `cody`, `default`, `lemma`

Required checks — a release needs all four green by name:

`test-3.11`, `test-3.12`, `test-3.13`, `fmt-check`

Eligible reviewers — only these accounts may approve:

`Blancbot`, `naranjobot`, `DMCBots`

A version is a record of three integers: `{ major, minor, patch }`.

## Requests

A request is a JSON object whose `kind` is `"Release"`, `"Publish"` or
`"Rollback"`. In clause the request type is an `enum Request` with one variant per
`kind`, decoded from an object whose `kind` names the variant, with that variant's
fields beside it.

### Release

```json
{
  "kind": "Release",
  "version": {"major": 0, "minor": 1, "patch": 1},
  "last_released": {"major": 0, "minor": 1, "patch": 0},
  "changelog_section": true,
  "checks": [
    {"name": "test-3.11", "green": true},
    {"name": "test-3.12", "green": true},
    {"name": "test-3.13", "green": true},
    {"name": "fmt-check", "green": true}
  ],
  "approvals": ["Blancbot"],
  "touches_github_dir": false,
  "window_open": true,
  "requested_by": "cody"
}
```

### Publish

```json
{
  "kind": "Publish",
  "version": {"major": 0, "minor": 1, "patch": 1},
  "on_registry": [{"major": 0, "minor": 1, "patch": 0}],
  "environment_approved": true,
  "release_merged": true,
  "requested_by": "cody"
}
```

### Rollback

```json
{
  "kind": "Rollback",
  "version": {"major": 0, "minor": 1, "patch": 1},
  "merged": true,
  "reason": "the wheel published without schemas",
  "requested_by": "cody"
}
```

## Rules

**Every variant, first:** `requested_by` must be one of the seats; otherwise deny.

**Release**

1. `version` must be strictly newer than `last_released` — compare major, then
   minor, then patch; otherwise deny
2. `changelog_section` must be true; otherwise deny
3. every required check must be present **and** green; a check that is missing is
   not green; otherwise deny
4. every entry in `approvals` must be an eligible reviewer; otherwise deny
5. the number of approvals must reach 2 when `touches_github_dir` is true, and 1
   otherwise; below that, needs_approval
6. `window_open` must be true; otherwise needs_approval (the Founder and CEO can
   direct a merge outside the window)
7. otherwise allow

**Publish**

1. `version` must not already be on the registry — PyPI is immutable and a
   filename cannot be uploaded twice; otherwise deny
2. `release_merged` must be true; otherwise needs_approval
3. `environment_approved` must be true; otherwise needs_approval
4. otherwise allow

**Rollback**

1. `reason` must not be empty; otherwise deny
2. `merged` must be true — there is nothing published to withdraw; otherwise deny
3. otherwise allow

A request satisfies one rule set only; the order inside a rule set is the order
they are listed in. The first rule that fires decides.
