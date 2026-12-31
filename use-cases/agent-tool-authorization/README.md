# P1 — an agent calls a tool outside its grant

## The pain

An agent runs with credentials broad enough to do its job and things it was
never meant to do: the email summariser that can also delete mail, the CRM tool
that reads any record when only one object type was needed (E1). In production
this is the most common incident shape — 62% of surveyed organisations saw an
agent reach data or systems outside its intended scope, and 56% found agents
connected to MCP servers security had never reviewed (E2). The mitigation the
field names is per-tool least privilege enforced *before* the call, with an
immutable record of what was allowed and why (E1, E5).

## What the contract decides

Given a tool call — agent, tool, environment, scope, data class — it returns
`allow`, `needs_approval`, or `deny`. Anything not explicitly granted is denied;
there is no "unknown, so continue".

| clause | fires when | verdict |
|---|---|---|
| `agent-unknown` | the agent has no entry in the grant table | deny |
| `tool-not-granted` | the tool is not in that agent's tool list | deny |
| `scope-not-granted` | the agent may not take this scope (read/write/delete/money) | deny |
| `data-class-exceeded` | the data is classified above the agent's ceiling | deny |
| `prod-destructive` | a granted `Delete` in `Prod` — permitted, but by a person | needs_approval |

## The build specification

[`SPEC.md`](SPEC.md) is the specification for the product this decision sits
inside: the request schema field by field, who supplies each fact, the audit
record, the threat model, the acceptance criteria, and the layout for the
repository that will implement it.

It also pins a second contract shape. [`gate-contract.clause`](gate-contract.clause)
(manifest [`expected-gate.json`](expected-gate.json)) takes the grant **in the
request** instead of from a `const` table, so one static contract serves every
agent and tenant and `proof.request_sha256` pins the entitlement that produced
the verdict. `contract.clause` stays as the legible one-file demonstration; both
are the same policy and both are tested.

The grant table in `contract.clause` *is* the policy, and it lives in the
contract, so the policy version is the contract hash:

```
Grant { agent: AgentId("build-agent"),
        tools: [ToolName("repo.read"), ToolName("repo.write")],
        scopes: [Read, Write], max_class: Internal }
```

`build-agent` reading production `Regulated` data fails the class ceiling —
`Regulated` is above its `Internal` maximum — and the deny carries that one
reason, `data-class-exceeded`. `refusal()` returns the first failing clause
only, so every deny in these contracts names a single reason.

## What the verdict gives an auditor

```json
{"verdict": "deny",
 "reasons": [{"clause": "tool-not-granted",
              "text": "agent research-agent has no grant for tool deploy",
              "evidence": ["research-agent", "deploy"]}],
 "proof": {"contract": "agent_tool_authorization", "lang": 2,
           "contract_sha256": "…", "request_sha256": "…", "checker": "0.1.0"}}
```

The clause name is the policy name an audit record wants, `evidence` is the
input, and `contract_sha256` is the policy version (E9). The request hash makes
the record binding: the same stored verdict cannot be re-pointed at a different
call.

## What it does not do

- **It does not inspect tool arguments.** Progent checks the arguments per call;
  this contract sees only the tool, scope and data class. Argument-level
  constraints are a deliberate next layer, not a claim made here.
- **It does not know whether the agent was injected.** It bounds what an
  injected agent can *do*, which is the layer that survives a compromised
  context window.
- **It does not mint or revoke credentials.** Turning a verdict into a
  short-lived token is the enforcement point's job (E1's intent gate).
- **It trusts the request.** If the caller misreports the data class, the
  contract decides the lie correctly. The enforcement point must not let the
  agent fill in its own `data_class`.

## Run it

```sh
PYTHONPATH=src python3 -m clause.cli check \
  use-cases/agent-tool-authorization/contract.clause \
  use-cases/agent-tool-authorization/requests/approve-prod-delete.json
# exit 1, clause "prod-destructive"
```

Seven fixtures cover every clause plus the allow paths; the manifest in
`expected.json` is enforced by `tests/test_use_cases.py`.

## Sources

E1 (OWASP ASI02 — least-privilege profiles, intent gate), E2 (Harness — 62%
out-of-scope, 56% unknown MCP servers), E5 (Progent — prior art, 41.2% → 2.2%
attack success). See [`../EVIDENCE.md`](../EVIDENCE.md).
