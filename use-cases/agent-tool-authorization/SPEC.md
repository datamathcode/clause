# Agent tool authorization — full specification

| field | value |
|---|---|
| status | draft, for implementation in a separate repository |
| version | 0.1.0 |
| date | 2026-12-31 |
| depends on | `clause` `lang 2`, `verdict/v1`, `diag/v1` |
| reference contract | [`contract.clause`](contract.clause) in this folder |
| working name | **toolgate** (alternatives: `intent-gate`, `grantd`) — a name, not a decision |

This is the build spec for the use case ranked highest in [`../README.md`](../README.md):
an agent calls a tool outside its grant, and nothing between the agent and the
credential stops it. The contract in this folder demonstrates the decision; this
document specifies the product around it — the facts it needs, the party
responsible for each fact, the audit record, the threat model, and what
"working" is measured against.

It is written to be implemented without reading the `clause` source: every
language feature it relies on is stated inline.

---

## 1. The problem

An agent holds a credential that reaches more than its task. The tool call is
legitimate — the tool exists, the agent is authenticated, the API answers — and
that is exactly why nothing stops it.

Recorded evidence, with the numbers as their sources state them (full citations
and source-quality notes in [`../EVIDENCE.md`](../EVIDENCE.md)):

| finding | figure | source |
|---|---|---|
| organisations that saw an agent reach data or systems outside its intended scope | 62% (31% repeatedly) | E2, 700 security leaders |
| organisations that found agents connected to MCP servers or tools security had not reviewed | 56% | E2 |
| organisations with an agent-related security incident in 12 months | 81% | E2 |
| the stated most common cause | an agent doing its job with too much freedom, not an attacker | E2 |
| attack success with a per-call privilege policy vs without | 41.2% → 2.2% (AgentDojo), 70.3% → 7.3% (ASB) | E5, Progent |
| the field's named mitigation | a pre-execution policy enforcement point ("intent gate") | E1, OWASP ASI02 |

The `G` numbers (G1, G2, G4) are the research gaps defined in
[`../../research/agentic-programming-languages/GAPS.md`](../../research/agentic-programming-languages/GAPS.md).

The pain is not that agents are malicious. It is that the only thing between an
agent and a destructive API call is a sentence in a system prompt, and a
sentence is not a boundary (E4).

### 1.1 Who has the pain

| persona | what they need | what they get today |
|---|---|---|
| platform engineer running agents | a way to grant "read repo, write branch, never merge" and have it hold | OAuth scopes that are all-or-nothing per provider |
| security engineer | evidence that a denied call was denied by a named rule | logs of what happened, not of what was refused |
| auditor | per-action record: policy name, policy version, inputs | a transcript and a chat message |
| agent developer | a legible denial to fix, not a 403 | an opaque error from a downstream API |

### 1.2 Jobs to be done

1. When an agent calls a tool, decide allow / needs_approval / deny **before**
   the call executes, on facts the caller cannot forge.
2. When the answer is deny, say which rule failed and on what inputs, so the
   agent can repair instead of retrying.
3. When a decision is questioned later, produce a record that names the policy,
   its version, and the inputs — re-checkable without the transcript.
4. When the policy changes, show what changed and prove the change matters.

---

## 2. What the product is

A decision service plus the enforcement points that call it.

```
   agent ──► MCP proxy / HTTP proxy / SDK  ──►  toolgate decide  ──►  tool
                    │                              │
                    │ facts (agent, tool, scope,   │ verdict/v1
                    │ environment, data class,     │
                    │ grant)                       ▼
                    │                          audit sink (append-only)
                    └── deny ──► agent            (verdict + request + identity)
```

Three components, one of which is the specification's centre of gravity:

1. **The contract** — a `clause` program that is a pure function from a request
   to a verdict. Static, versioned, hashed. Section 4.
2. **The enforcement point (PEP)** — assembles the request from authoritative
   facts, calls the contract, enforces the verdict, appends the record. Section 6.
3. **The registry and grant store** — who the agents are, what tools exist, and
   what each agent may do. Section 5.

The decision itself is a pure function with no I/O, no clock and no randomness.
That is not an implementation detail; it is what makes the record re-checkable
offline, on any machine, years later.

---

## 3. Scope

### In scope (v1)

- Per-tool authorization for tool calls made by agents, over MCP, HTTP, or an SDK.
- Default deny: an agent with no grant is refused, not passed through.
- Escalation to a human for a defined narrow set of conditions (production
  destructive scope), recorded as an approval hold.
- A verdict record sufficient for SOC 2 `authorization_decision` evidence and
  EU AI Act Art. 12/19 logging (E9, E8).
- Policy authoring by a model, with the checker's diagnostics as the feedback
  loop, and a published defect-detection score for the policy language (E6, G2).

### Out of scope (v1)

| excluded | why | where it could go |
|---|---|---|
| prompt-injection detection | the gate bounds what an injected agent *can do*; detecting injection is a different product | v2 with content inspection |
| argument-level constraints (e.g. "read only rows of this tenant") | needs a richer request than v1 carries; Progent does this (E5) | v1.1, `args` sub-object |
| minting short-lived credentials | the stronger half of the fix (E4), and a bigger system | v1.1 via the IdP |
| money movement | different fact set, different liability (E10) | separate use case, deferred |
| human review of the *content* of an action | oversight is a separate decision | [`../human-oversight/`](../human-oversight/) |

---

## 4. The decision

### 4.1 Request schema

The request is the complete input. Every field is a fact the PEP supplies from
an authoritative source; none is supplied by the agent (section 6.2).

```json
{
  "kind": "ToolCall",
  "agent": "build-agent",
  "tool": "repo.write",
  "environment": { "kind": "Prod" },
  "scope": { "kind": "Write" },
  "data_class": { "kind": "Internal" },
  "grant": {
    "tools": ["repo.read", "repo.write"],
    "scopes": [{ "kind": "Read" }, { "kind": "Write" }],
    "max_class": { "kind": "Internal" }
  }
}
```

| field | type | source of truth | notes |
|---|---|---|---|
| `kind` | `ToolCall` | — | enum discriminant; the decoder requires `kind` on every enum |
| `agent` | brand `AgentId` = `Text(pat: "^[a-z][a-z0-9-]*$")` | agent registry | a malformed id is a decode error, not a deny |
| `tool` | brand `ToolName` = `Text(pat: "^[a-z][a-z0-9_.-]*$")` | tool registry | pinned; an unregistered tool has no grant |
| `environment` | enum `Prod \| Staging \| Dev` | deployment manifest | supplied, never inferred |
| `scope` | enum `Read \| Write \| Delete \| Money` | derived from the tool's declared capability, not the agent's claim | see 6.3 |
| `data_class` | enum `Public \| Internal \| Confidential \| Regulated` | data catalogue, from the resource the tool will touch | the hardest fact to supply; see 6.4 |
| `grant` | record of three lists | grant store | the agent's entitlement as of this call |

### 4.2 The contract

Universal and static: one program for every tenant, agent and tool. The grant
travels in the request instead of sitting in a `const` table in the contract.

Reasons, in order of weight:

1. **No imports.** `clause` has no imports and no file I/O, so a grant table in
   the contract would have to be regenerated per tenant and per grant change.
   That makes every entitlement edit a new policy version, which makes the
   policy hash useless as a change signal — it would change daily.
2. **The audit record pins it anyway.** `proof.request_sha256` covers the grant
   that was used, so a later reader can prove which entitlement produced the
   verdict.
3. **It keeps the defect-detection score meaningful.** The contract is the
   logic; the defect benchmark measures changes to the logic, not to data.
4. **Performance.** The contract does membership tests over the agent's own
   short lists, so there is no linear scan over every grant in the fleet.

The contract's own grant-table variant is still shipped as
[`contract.clause`](contract.clause) because it makes the rule legible in one
file; the product uses the request-carries-grant shape, shipped as
[`gate-contract.clause`](gate-contract.clause). Both are the same policy, but
their request schemas differ: each manifest's fixtures apply only to the
contract they declare — [`expected.json`](expected.json) →
[`contract.clause`](contract.clause), [`expected-gate.json`](expected-gate.json)
→ [`gate-contract.clause`](gate-contract.clause).

The deciding order (first failure wins; every deny carries exactly one reason):

| # | clause | condition | verdict |
|---|---|---|---|
| 1 | `agent-unknown` | no grant is present for the agent | deny |
| 2 | `tool-not-granted` | the tool is not in `grant.tools` | deny |
| 3 | `scope-not-granted` | the scope is not in `grant.scopes` | deny |
| 4 | `data-class-exceeded` | `rank(data_class) > rank(grant.max_class)` | deny |
| 5 | `prod-destructive` | granted `Delete` while `environment == Prod` | needs_approval |
| — | allow | none of the above | allow |

`rank` is `Public=0, Internal=1, Confidential=2, Regulated=3`, written as an
exhaustive `match` so a new data class is a compile error, not a silent allow.

### 4.3 Output

`verdict/v1`, unchanged from the language:

```json
{"verdict": "deny",
 "reasons": [{"clause": "tool-not-granted",
              "text": "agent research-agent has no grant for tool deploy",
              "evidence": ["research-agent", "deploy"]}],
 "proof": {"contract": "toolgate_authorization", "lang": 2,
           "contract_sha256": "…", "request_sha256": "…", "checker": "0.1.0"}}
```

Two properties the product must not paper over:

- **`Allow` carries no reason and no evidence.** It is a unit variant. The audit
  answer for an allowed call is the verdict **plus the request it pins**. Any UI
  that shows "allowed because X" on an allow path is showing the request, not
  the verdict, and must say so.
- **`Deny` carries one reason per clause that failed first.** The contract
  returns the first failure only. Reporting every failure would require the
  contract to accumulate reasons, which is a policy decision, not a bug fix.

Exit codes follow the CLI: `0` allow, `1` needs_approval, `2` deny, `3`
compile or decode error. A `3` is never an authorization decision: the PEP must
treat it as deny and page, because it means the policy or the request is broken.

### 4.4 What must not change

- The decision path makes no network call. The contract is loaded once and
  evaluated in-process; the CLI and the library are the same code.
- The contract is canonical (`clause fmt`) before hashing, so a reformat does
  not change `contract_sha256`, and a semantic edit cannot leave it unchanged
  (G4).
- `Allow` is never the default for an unknown input. The decode boundary refuses
  an unknown field (`D1001`/`D1002`), and an unknown agent is a deny.

---

## 5. Registry and grants

### 5.1 Entities

| entity | key | attributes | source |
|---|---|---|---|
| agent | `AgentId` | owner, environment, lifecycle state | agent registry (SCIM / IdP client, or a signed manifest) |
| tool | `ToolName` | server, declared scope(s), destructive flag, environments | tool registry, reconciled from MCP `tools/list` |
| grant | `(agent, tool)` | scopes, max data class, expiry | grant store, derived from roles, never edited per call |
| data class | resource | classification label | data catalogue / CMDB |

### 5.2 Grant shape

```
Grant { tools: List<ToolName>, scopes: List<Scope>, max_class: DataClass }
```

A grant is the agent's entitlement, flattened and denormalised for one call. The
grant store may be relational, but what crosses the boundary is this record, and
its hash is pinned in the audit record.

### 5.3 Grant freshness

- Grants are read at call time from a cache with a TTL (default 60 s) and a
  version. Revocation propagation target: 60 s p95, 5 min p99.
- When the grant store provides a cache version, recording it on the request as
  `grant.version` is a v1.1 addition — v1's request schema (4.1) carries no
  version field — so that a stale version is visible in the record rather than
  invisible.
- A revoke that must be immediate is a different mechanism (credential
  withdrawal, section 6.5), not a cache flush.

---

## 6. Enforcement

### 6.1 Shapes

| shape | intercepts | notes |
|---|---|---|
| MCP proxy | `tools/call` on a local MCP server | the fastest path for agents already using MCP; the proxy is the PEP |
| HTTP egress proxy | outbound calls to registered APIs | for tool servers that are plain HTTP; requires a tool→route map |
| SDK wrapper | in-process, library call | for first-party agents; cheapest to test, easiest to bypass |

All three call the same `decide` function with the same request shape. A PEP
must be able to answer "which of the three carried this call" in the record.

### 6.2 Facts are the PEP's, not the agent's

The single most important property of the system: **the agent never supplies
its own facts.** Concretely:

- `agent` comes from the authenticated identity the PEP verified (mTLS
  certificate, OIDC token subject, MCP session identity) — never from a header
  or a tool argument the model can write.
- `tool` and `scope` come from the tool registry entry for the resolved route,
  not from the call's arguments.
- `data_class` comes from the resource the tool will touch, resolved by the PEP
  from the catalogue, not from the model's description of what it is doing.
- `environment` comes from the deployment manifest the PEP runs under.

If the PEP cannot resolve a fact, the decision is deny (`agent-unknown` or a
decode error), never "assume the safest value" — a fabricated `Public` is how
the class ceiling gets defeated.

### 6.3 Scope derivation

Scope is a property of what the tool can do, not of what the agent says it is
doing. The tool registry entry declares one or more scopes; the request carries
the scope of the operation being performed. An operation whose scope is not
declared for that tool is a registry defect and a deny.

### 6.4 Data class resolution

The weakest link, stated plainly: classifying the resource is a policy problem
the gate cannot solve, only enforce. v1 requires the PEP to resolve a class for
every call; a call with no resolved class is denied. v1.1 may accept a
per-tool default class for tools whose blast radius is a single known store.

### 6.5 Fail-closed and bypass

- No answer from the decision function within the budget (5 ms p99 locally,
  10 ms hard limit): deny, record `timed_out`.
- The decision function is in-process and has no dependencies, so this is a
  guard against a bug, not a network partition.
- A call that does not traverse a PEP is out of the system's reach. Network
  policy must deny agent egress except through a PEP; the gate is one layer, not
  the only one. Say this in the docs rather than implying coverage.

---

## 7. The audit record

The gate produces the decision; the recorder produces the evidence. One record
per call, written before the tool executes for allow, and on every deny.

```json
{
  "schema": "toolgate/decision/1",
  "decision_id": "01J…",
  "at": "2026-12-31T02:41:42Z",
  "principal": {"agent": "build-agent", "identity": "spiffe://…/build-agent",
                "issuer": "idp", "expires_at": "…"},
  "call": {"tool": "repo.write", "route": "github://contents", "scope": "Write",
           "environment": "Prod", "data_class": "Internal"},
  "authorization_decision": {
    "policy": "toolgate_authorization",
    "policy_version": "<contract_sha256>",
    "request_sha256": "…",
    "verdict": "allow",
    "clauses": []
  },
  "approval_ref": null,
  "outcome": "executed",
  "prev_digest": "…",
  "digest": "…"
}
```

Field notes:

- `authorization_decision` is the SOC 2 vocabulary (E9): policy name, policy
  version, and the inputs that produced the allow or deny. `request_sha256`
  pins the full input; the recorder stores the request body beside the record
  so the hash can be re-derived.
- `approval_ref` is populated only for `needs_approval` holds: ticket, approver,
  and the threshold in force at decision time.
- `clauses` lists the firing clause(s) for deny and escalate. It is empty on
  allow, and the record must not pretend otherwise (section 4.3).
- `prev_digest`/`digest` make the log append-only and tamper-evident. This is
  the recorder's job; the language has no I/O and does not sign anything.
- Retention: at least six months (EU AI Act Art. 19/26(6)); a configurable
  policy for longer. The record must be exportable as newline-delimited JSON.

---

## 8. Threat model

| # | threat | mitigation | residual |
|---|---|---|---|
| T1 | the agent fabricates a permissive fact (its own data class, scope) | facts assembled by the PEP from authenticated identity and the registry (6.2) | a compromised PEP host |
| T2 | a stale allow is replayed for a different call | record binds `request_sha256`; the recorder stores the request; a replay of a different call does not hash the same | an identical call replayed is indistinguishable — acceptable, it is the same decision |
| T3 | a malicious MCP server advertises an unregistered tool | tool registry pinning; unknown tool → deny; reconciliation diffs `tools/list` against the registry and alerts | a registered tool whose server turns hostile — argument constraints are v1.1 |
| T4 | the agent bypasses the PEP | network egress default-deny; PEP identity in the record; alert on tool traffic with no decision record | in-process SDK shape (6.1) is bypassable by design; use it for first-party only |
| T5 | grant drift — the store and the registry disagree | daily reconciliation; cache version in the record when the store provides one (5.3, v1.1); drift metric | window between drift and detection (target < 24 h) |
| T6 | policy tampering | contract hash pinned per deployment; a changed contract is a new version and a reviewed diff (`clause diff`); CI runs the fixture suite and the defect benchmark | a compromised deploy pipeline |
| T7 | confused deputy — the agent acts for a user without delegation | request carries `delegation` in v1.1; v1 denies tool use that requires a human principal unless the grant is `Autonomous` | v1 has no delegation model at all; state it |
| T8 | escalation flood to exhaust approvers | escalation is narrow by design (one clause, prod + Delete); rate limit holds per agent; the inverted-U finding (E7) is why "escalate more" is not a fix | a determined flood can still bury one legitimate hold |

Deliberately not defended against in v1: prompt injection (the gate bounds
effects, not intent), model misalignment, and an operator who grants too much.
The last is the largest residual risk in practice, and the registry's review
process is where it is managed.

---

## 9. Policy lifecycle

1. **Author.** A model or a person writes the contract; `clause check` localises
   every defect to a span with a `fix` (`diag/v1` fields `id`, `span`, `found`,
   `expected`, `fix`).
2. **Test.** Each fixture manifest (`expected.json` for `contract.clause`,
   `expected-gate.json` for `gate-contract.clause`) declares the verdict, exit
   code and firing clause for each request; the suite fails if any contract
   stops exercising all three verdicts.
3. **Review.** A policy diff is reviewed like code: `clause diff old new` prints
   Added/Removed/Changed declarations by canonical form; the contract hash is
   the version.
4. **Prove the change matters.** The perturbation benchmark applies neutral and
   meaningful edits and asserts that neutral edits move neither the verdict nor
   the hash, and meaningful edits move both (G4). A policy change that moves
   nothing is either a no-op or an untested path.
5. **Roll out.** Contract versions are pinned per environment; a rollback is a
   pin to the previous hash, not a rebuild.
6. **Retire.** Old hashes stay resolvable in the audit record forever; the
   contract source is archived with the release.

---

## 10. Interfaces

### 10.1 Library

```python
from toolgate import decide, load_contract

contract = load_contract("contract.clause")      # parses, checks, hashes
verdict = decide(contract, request_dict)          # -> verdict/v1 dict
```

Raises on a malformed contract at load (a broken policy must not start), returns
a `diag/v1` list on a malformed request.

### 10.2 CLI

```
toolgate check CONTRACT REQUEST.json        # exit 0/1/2/3, verdict/v1 on stdout
toolgate explain CONTRACT REQUEST.json      # human-readable: clause, evidence, pinning
toolgate fmt --check CONTRACT               # canonical form, for CI
toolgate diff OLD NEW                       # policy change review
```

### 10.3 HTTP

```
POST /v1/decide        {"contract": "…", "request": {…}}  -> 200 verdict/v1
POST /v1/hold          {"decision_id": "…", "ticket": "…"} -> 200 approval record
GET  /v1/decisions/{id}                                     -> audit record
GET  /healthz · /readyz                                     -> 200
```

The decide endpoint is stateless and side-effect free apart from emitting the
audit event. A `needs_approval` verdict returns a `decision_id`; the approval
endpoint records who resolved it and against which ticket.

### 10.4 MCP

`toolgate mcp` exposes `toolgate_check` as an MCP tool so an agent can pre-flight
a call and read the denial before making it. The proxy remains authoritative;
the tool is for repair, not enforcement.

---

## 11. Non-functional targets

| property | target | why |
|---|---|---|
| decision latency | p99 < 5 ms in-process, 10 ms hard limit | the gate must be cheaper than the call it guards |
| availability | follows the caller; no external dependency on the decision path | there is nothing to fail over to |
| determinism | same contract + same request ⇒ byte-identical verdict | the record is re-checkable (G1) |
| policy load | < 50 ms for a 200-line contract | cold start |
| record write | p99 < 20 ms, durable before the tool executes | an executed action with no record is the failure mode |
| contract size | grows with rules, not with tenants | universal contract (4.2) |

---

## 12. Testing

| level | what | gate |
|---|---|---|
| unit | the contract against its fixture manifest: verdict, exit code, firing clause, decode diagnostics | required |
| property | default deny: no grant ⇒ deny; monotonicity: removing a tool from a grant cannot turn a deny into an allow; adding a scope to the request cannot turn a deny into an allow | required |
| adversarial | 20+ requests that try to widen facts: unknown agent, unregistered tool, over-class data, prod delete without approval, malformed enum, extra field | required |
| drift | perturbation suite: neutral edits move neither verdict nor hash; meaningful edits move both | required |
| integration | MCP proxy and HTTP proxy end-to-end against a stub tool server | required |
| latency | p99 under the targets in section 11 on the reference host | required |
| record | hash chain verifies; a tampered record is detected; export replays | required |

Acceptance is not "the tests pass"; it is "the fixture manifest and the
adversarial suite fail when the contract is weakened". The defect benchmark
(G2) exists because a checker that accepts everything passes every test.

---

## 13. Acceptance criteria

Numbered so a reviewer can disagree with one:

1. A call from an agent with no grant is denied with clause `agent-unknown`, and
   the record carries the identity the PEP authenticated.
2. A call to a tool outside the grant is denied with `tool-not-granted`, and the
   agent's repair loop can see which tool was refused.
3. A call whose data class exceeds the grant ceiling is denied with
   `data-class-exceeded`, and the record shows both classes.
4. A granted `Delete` in `Prod` returns `needs_approval` and a `decision_id`;
   resolving it with a ticket appends an `approval_ref`; resolving it without a
   ticket is refused.
5. `Allow` records contain no clause list, and the UI shows "allowed: inputs
   pinned by request hash", never a fabricated reason.
6. A malformed request (unknown field, bad brand, missing `kind`) exits 3 with a
   `diag/v1` id and is never treated as allow.
7. Reformatting the contract leaves `contract_sha256` unchanged; changing a
   comparison changes it and changes at least one fixture's verdict.
8. The record for any decision can be re-checked offline: contract + request
   reproduce the verdict byte for byte.
9. The MCP proxy denies a call to a tool absent from the registry without
   contacting the tool server.
10. The suite fails when any of the five clauses is deleted from the contract.

---

## 14. Open questions

1. **Delegation.** v1 has no model for "agent acts for a human". Is a separate
   `delegation` fact enough, or does the grant need a principal dimension?
2. **Credential minting.** Does v1.1 mint per-call short-lived credentials, or
   keep brokering at the proxy? Minting removes the blast radius; it also moves
   the product into the IdP's territory.
3. **Data classification.** Who owns it, and what is the acceptable default when
   a resource is unclassified — deny (v1) or inherit a tool default?
4. **Argument constraints.** Progent-style per-argument policy is the obvious
   next step and needs a request shape the language can type. Is a typed `args`
   sub-object enough, or does it need a query language?
5. **Multi-tenant hosting.** One contract per environment, or one per tenant?
   Section 4.2 argues one universal contract; a tenant-specific rule set would
   break that.

---

## 15. Layout for the implementing repository

```
contract/            the clause contract + its fixtures + manifest (copy from here)
src/toolgate/        contract loading, decide, request assembly, record writer
src/toolgate/pep/    mcp.py, http.py, sdk.py
src/toolgate/registry/  agents, tools, grants, class resolver
tests/               fixture, property, adversarial, drift, integration, record
docs/                this spec, the threat model, the record schema
```

The contract and its fixtures are the boundary between this repo and that one:
the spec pins behaviour, the fixtures pin it executably, and neither depends on
the implementation language of the PEP.

---

## Appendix A — worked decisions

Allow, staging read:

```json
{"verdict": "allow", "reasons": [],
 "proof": {"contract": "agent_tool_authorization", "lang": 2,
           "contract_sha256": "…", "request_sha256": "…", "checker": "0.1.0"}}
```

Deny, tool not granted:

```json
{"verdict": "deny",
 "reasons": [{"clause": "tool-not-granted",
              "text": "agent research-agent has no grant for tool deploy",
              "evidence": ["research-agent", "deploy"]}]}
```

Escalate, granted delete in production:

```json
{"verdict": "needs_approval",
 "reasons": [{"clause": "prod-destructive",
              "text": "agent ops-agent asks to delete in prod; a person must approve",
              "evidence": ["ops-agent", "db.migrate", "Delete"]}]}
```

These are the real outputs of the shipped contract and its fixtures; the
appendix exists so a reader can check the spec against the artifact.

## Appendix B — mapping to the sources

| requirement | source |
|---|---|
| per-tool least privilege, pre-execution policy decision, immutable logs | E1 OWASP ASI02 |
| out-of-scope access is the modal incident | E2 Harness |
| per-call privilege policy measurably reduces attack success | E5 Progent |
| `authorization_decision` = policy name, version, inputs | E9 SOC 2 evidence |
| prose policy without runtime evaluation is not a control | E6 GAVEL |
| logs retained ≥ six months; automatic recording required | E8 EU AI Act Art. 12/19/26 |
| escalate narrowly, or oversight degrades | E7 Oversight Has a Capacity |
