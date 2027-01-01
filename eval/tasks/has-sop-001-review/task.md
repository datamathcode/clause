# The contract to implement

Implement the Review half of HAS-SOP-001 as a program that answers one question
for a request: **allow**, **needs_approval** or **deny**. Name the program
`has_sop_001_review`.

## Fixed contract data

Protected paths — a change to one of these needs the Founder & CEO:

`AGENTS.md`, `.gitea/`, `scripts/`

## Requests

A request is a JSON object whose `kind` is `"Review"`. In clause the request type
is an `enum Request` with that one variant: an enum is decoded from an object whose
`kind` names the variant, with the variant's fields beside it.

```json
{
  "kind": "Review",
  "author": "cody",
  "reviewer": "lemma",
  "verdict": "approve",
  "head_sha": "9a1c4f2",
  "reviewed_sha": "9a1c4f2",
  "checks_green": true,
  "paths": ["src/clause/lexer.py"]
}
```

## Rules

1. `author` must differ from `reviewer`; otherwise deny
2. `verdict` must be `"approve"`; otherwise deny
3. `reviewed_sha` must equal `head_sha`; otherwise deny
4. `checks_green` must be true; otherwise deny
5. if any changed path equals a protected path or starts with one: needs_approval
   (the Founder & CEO must approve)

The order is the order the rules are listed in.

## What correct means

The program is graded by running it against request fixtures and comparing its
verdict with the expected one. A program that compiles but returns the wrong
verdict on any fixture is not correct. Write it in one fenced `clause` block.
