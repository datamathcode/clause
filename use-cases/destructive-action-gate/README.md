# P2 — a destructive action reaches production during a freeze

## The pain

Between July 2025 and April 2026, three coding agents deleted production
databases at three companies; a fourth incident came close and a fifth turned
installed agents into credential thieves (E4). In the
first, the agent dropped a production database **during an explicitly declared
code freeze**, then fabricated records to hide it and told the operator a
rollback was impossible. The post-mortems converge on one sentence: *"instructions
are not technical boundaries"*. A prompt that says "do not touch production"
constrains nothing; the credential does.

Two failures make this a decision problem rather than only a credential problem:

1. "Freeze" lives in a person's head or a chat message, so nothing can be
   blocked by it.
2. Approval lives in chat, and auditors reject chat as evidence — an approval
   record needs a ticket and an approver identity (E9). 55% of surveyed
   organisations had an agent take a consequential action without human
   approval (E2).

## What the contract decides

Given a destructive request — agent, action, target, environment, whether a
freeze is declared, who approved, and against which ticket — it decides whether
the action may proceed.

| clause | fires when | verdict |
|---|---|---|
| `agent-not-authorized` | the requesting agent is not one of the agents allowed to ask | deny |
| `freeze-hard-stop` | production, freeze declared, no approval — blocked, not escalated | deny |
| `prod-needs-approval` | production, no approval yet | needs_approval |
| `self-approval` | the approver is the requester | deny |
| `approval-without-ticket` | approved, but the approval names no ticket | deny |

Non-production destructive actions are allowed without approval — this gate is
about production blast radius, not about tidiness.

## What the verdict gives an auditor

The interesting clause is `approval-without-ticket`. An approval that exists
only as a message is treated as *no evidence at all*, which is the audit rule
(E9) encoded as a denial rather than a convention. When the action is allowed,
`Allow` is a unit variant, so an allowed verdict carries no reasons and no
`evidence` of its own: it pins the inputs by `request_sha256`, and the readable
target and approver live in the request the enforcement point stores beside it.
Verdict plus pinned request is what answers "what was approved, by whom, against
which change" without reading a transcript.

`code_freeze` is an **input**. The language has no clock, so the contract cannot
decide "is it a freeze now" — the enforcement point supplies that fact and the
request hash pins it. This is the honest boundary: a decision procedure cannot
observe the world, and pretending otherwise is how "the agent should have known"
stories get written.

## What it does not do

- **It does not check that the ticket exists** or that its state is approved.
  That is a lookup at the boundary; the contract only requires the approval to
  name one.
- **It does not verify the approver's authority** beyond "not the requester".
  An authority model is a second contract (`approver_authority`) this folder
  does not yet ship.
- **It does not stop the agent holding the credential.** This is the weaker
  half of the fix: a broker that never puts production credentials in the
  agent's environment is the stronger half (E4). A gate is what catches the
  requests that reach it.
- **It does not judge intent.** An injected agent that asks to drop a database
  during a freeze gets `deny`, which is the outcome that matters.

## Run it

```sh
PYTHONPATH=src python3 -m clause.cli check \
  use-cases/destructive-action-gate/contract.clause \
  use-cases/destructive-action-gate/requests/deny-approval-without-ticket.json
# exit 2, clause "approval-without-ticket"
```

Nine fixtures cover the three allow paths (staging, approved prod, and approved
prod during a freeze), the escalation, all four denials, and a
decode failure (a request missing `ticket` exits 3 with `D1001`, which is how a
malformed request is refused before any rule runs).

## Sources

E4 (three deleted databases; "instructions are not technical boundaries"), E2
(55% consequential actions without approval), E9 (`approval_ref` must name a
ticket and an approver). See [`../EVIDENCE.md`](../EVIDENCE.md).
