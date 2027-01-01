# use cases

`clause`'s frontier claims are about decisions that someone else will later
re-check. Toy contracts cannot test that. This folder holds decision procedures
reconstructed from failure modes that were actually recorded in production:
agents deleting databases, tools called outside their grant, high-risk
decisions finalized without a real review.

Four cases are built in full — a contract, fixtures, a manifest, and tests that
run them. One more is mapped but deferred. P4 carries a contract-defined
escalation payload; what that payload can and cannot carry across the boundary is
measured in [`../research/agentic-programming-languages/ESCALATION.md`](../research/agentic-programming-languages/ESCALATION.md).

| # | pain point | evidence | status | folder |
|---|---|---|---|---|
| P1 | an agent calls a tool outside its grant; nothing between the agent and the credential | E1, E2, E5 | **built** | [`agent-tool-authorization/`](agent-tool-authorization/) |
| P2 | a destructive action reaches production during a freeze, approved in chat, with no usable record | E2, E4, E9 | **built** | [`destructive-action-gate/`](destructive-action-gate/) |
| P3 | a high-risk decision is finalized with "a human approved" that is not oversight | E3, E6, E7, E8 | **built** | [`human-oversight/`](human-oversight/) |
| P4 | an agent moves money within limits nobody can reconstruct afterwards | E10 | **built** | [`spend-approval/`](spend-approval/) |
| P5 | an agent's change lands in production without a gate that could block it | E3, E9 | deferred | — |

The sources, what each actually says, and what would falsify the case built on
it are in [`EVIDENCE.md`](EVIDENCE.md). Read that before quoting any number here.

P1 carries a full build specification — [`agent-tool-authorization/SPEC.md`](agent-tool-authorization/SPEC.md) —
written so the use case can be implemented in its own repository: request
schema, enforcement points, audit record, threat model, acceptance criteria.

## Why these three shapes

Each case is a different kind of decision, not a different topic:

| contract | the question it decides | clauses that fire |
|---|---|---|
| `agent_tool_authorization` | may this agent call this tool on this data? | `agent-unknown`, `tool-not-granted`, `scope-not-granted`, `data-class-exceeded`, `prod-destructive` |
| `destructive_action_gate` | may this destructive action proceed, and on what evidence? | `agent-not-authorized`, `freeze-hard-stop`, `prod-needs-approval`, `self-approval`, `approval-without-ticket` |
| `human_oversight` | may this high-risk decision be finalized? | `review-required`, `reviewer-missing`, `reviewer-not-qualified`, `self-review`, `review-stale` |

Between them they exercise every verdict the language has, both request shapes
(an `enum` with variants, a `record`), `Option` destructuring, brand
refinements, a constant policy table, and the decode boundary.

## What a verdict gives an auditor

The field's audit schemas ask for an `authorization_decision` — the policy name,
its version, and the inputs that produced an allow or a deny — and an
`approval_ref` — the ticket and the approver identity, with the gate's threshold
at decision time (E9). A `verdict/v1` object already carries most of that:

```json
{"verdict": "deny",
 "reasons": [{"clause": "approval-without-ticket",
              "text": "approval by seat-lead is not evidence until it names a ticket",
              "evidence": ["seat-lead", "prod-db-1"]}],
 "proof": {"contract": "destructive_action_gate", "lang": 2,
           "contract_sha256": "…", "request_sha256": "…", "checker": "0.1.0"}}
```

`reasons[0].clause` is the policy name, `evidence` is the inputs that mattered,
and `proof.contract_sha256` pins the policy version. What is *not* there: an
identity for the agent, a timestamp, and a signature. Those belong to the
enforcing caller, which must add them to the record it stores.

## What these contracts do not do

Being precise about this is the point of the folder, not a disclaimer.

- **They do not enforce.** `clause` returns a verdict; the caller must refuse
  the action. A verdict that is logged and then ignored is worse than none.
- **They do not log.** No I/O, no clock, no signatures. The tamper-evident part
  of the audit trail (hash chain, WORM storage, signed checkpoints) is outside
  the language and must be built by whoever stores the verdict.
- **They do not see the agent's reasoning.** Facts arrive decoded at the
  boundary. If the caller lies in the request, the contract decides a lie
  correctly — which is why the request hash matters.
- **They do not judge intent.** Nothing here detects prompt injection. The
  contracts bound what an injected agent can *do*, which is the layer that
  survives a compromised model.
- **They are not a finished policy.** The grant table, qualified reviewers and
  thresholds are placeholders shaped like the real decisions, not an
  organisation's actual authority model.

## Prior art, stated plainly

Progent ships a JSON policy language for agent privilege control and measured a
drop in attack success from 41.2% to 2.2% on AgentDojo (E5); OPA and Cedar are
mature policy engines. `clause` is not competing on expressiveness or on
enforcement. Its narrower claim is that the decision itself is a typed total
function whose output names the clause and the evidence, and that a model can
author it from diagnostics. Whether that is *better* than Cedar or Progent for
these three cases is a hypothesis this folder makes testable — not a result.

## Running it

```sh
python3 -m unittest discover -s tests -v            # the whole suite, incl. these cases

# one decision by hand
PYTHONPATH=src python3 -m clause.cli check \
    use-cases/agent-tool-authorization/contract.clause \
    use-cases/agent-tool-authorization/requests/deny-tool.json
```

Every contract is in canonical form, so its `contract_sha256` is stable across
formatting; `clause fmt --check` passes on all three. Canonical form drops `//`
comments, which is why these contracts carry none: the narrative lives in each
case's README, and the hashed file stays the policy, not a document with a
policy inside it.

Each case ships an `expected.json` manifest. `tests/test_use_cases.py` asserts
that the contract checks clean, that every fixture reaches its declared verdict,
exit code and firing clause, that decode failures name their diagnostic, and
that every contract exercises all three verdicts — so a fixture that quietly
stops testing what its name claims fails the suite.

## Relation to the claim register

These cases are the real request shapes that G1 (a verdict as a proof object)
and G4 (evidence under perturbation) were missing. G1's drift experiment can
now be run on contracts that look like production policy rather than on toys;
G4's perturbation benchmark has three more surfaces to edit — a grant table, an
approval rule, and a reviewer list — where a semantically meaningful change must
change the verdict and a comment must not change the hash.
