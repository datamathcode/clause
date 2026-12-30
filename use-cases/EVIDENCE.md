# Evidence

What each source actually says, where it came from, how much weight it carries,
and what would make the use case built on it wrong. Numbers are quoted as the
source states them; where a source is a vendor describing its own market, that
is marked, because a survey sponsored by a seller of the remedy is weaker
evidence than a regulation or a benchmark.

Two rules for anyone editing this file:

- a number here must be reproducible from the linked page, not from a summary of
  it;
- if a source turns out to say something different, correct the entry and the
  case that cites it in the same commit.

---

## E1 — OWASP Top 10 for Agentic Applications 2026, ASI02: Tool Misuse and Exploitation

**Publisher:** OWASP Gen AI Security Project. **Quality:** community standard,
expert-authored, not measured data.

**What it says.** Agents misuse *legitimate* tools: "Agents can misuse
legitimate tools due to prompt injection, misalignment, or unsafe delegation or
ambiguous instruction – leading to data exfiltration, tool output manipulation
or workflow hijacking." Its examples are the shape of the first use case: "Email
summarizer can delete or send mail without confirmation"; "Salesforce tool can
get any record even though only the Opportunity object is required by the
agent."

Its mitigations name the two halves this folder separates:

- "**Least Agency and Least Privilege for Tools.** Define per-tool
  least-privilege profiles (scopes, maximum rate, and egress allowlists)…"
- "**Policy Enforcement Middleware ("Intent Gate").** Treat LLM or planner
  outputs as untrusted. A pre-execution Policy Enforcement Point (PEP/PDP)
  validates intent and arguments, enforces schemas and rate limits, issues
  short-lived credentials, and revokes or audits on drift."
- "**Logging, Monitoring, and Drift Detection.** Maintain immutable logs of all
  tool invocations and parameter changes."

**What would falsify P1.** Evidence that per-tool least-privilege grants do not
reduce out-of-scope actions compared with prompt-only constraints. Progent's
benchmark (E5) points the other way, but on synthetic attacks, not production.

**URL:** <https://genai.owasp.org/agentic-applications-2026/asi02-tool-misuse-and-exploitation/>

---

## E2 — Harness, "Your AI agents don't need a hacker" (2026-12-21)

**Publisher:** Harness (sells AI posture tooling). **Quality:** vendor-sponsored
survey of 700 security leaders and practitioners; self-reported, respondent-
defined terms.

**What it says.** "81% of organizations had an AI agent-related security
incident in the past 12 months, and 59% had more than one. The most common cause
was an agent doing its job with too much freedom, not an attacker."

The per-incident breakdown is the useful part:

| incident | share |
|---|---|
| agent accessed data or systems outside its intended scope | 62% (31% repeatedly) |
| prompt injection | 57% |
| agent connecting to MCP servers or tools security did not know about | 56% |
| agent took a consequential action without human approval | 55% |
| agent leaked sensitive data in outputs or logs | 53% |
| agent identity compromised or impersonated | 51% |

Against that: 92% say they are fully prepared to detect and respond, 91% say
agent policies are "mandatory, consistently applied, and technically enforced",
87% claim full visibility. 64% say employees bypass controls that slow
deployment.

**What would falsify P1/P2.** A re-read of the same incidents finding that the
"out of scope" access was in fact permitted by a written policy — i.e. that the
problem is missing scope definitions rather than missing enforcement. That
distinction matters and this survey cannot make it.

**URL:** <https://www.harness.io/blog/ai-agent-security-incidents-no-attacker>

---

## E3 — ServiceNow, "Deployed but ungoverned: the state of agentic security" (2026-10-20)

**Publisher:** ServiceNow (sells agentic security). **Quality:** vendor survey,
3,766 security leaders, 20 countries, 8 industries; self-reported.

**What it says.** 90% had an agentic security incident in the last year; only
36% of those contained it in under 24 hours. 13% have a "defensible" agentic
security posture. 29% discovered agents in production they did not know existed.

The three numbers this folder is built on:

- **32%** have "a mandatory automated gate that blocks deployment until an AI
  agent passes a defined security check" — "A gate that isn't required isn't a
  gate."
- **47%** "can produce a complete evidence package on demand".
- **66%** "cannot act automatically when an agent behaves anomalously".

**What would falsify P3/P5.** Evidence that the 47% figure includes
organisations whose package survives an auditor's sample rather than a dashboard
export. The survey does not test the artifacts.

**URL:** <https://www.servicenow.com/workflow/ethics/state-agentic-security.html>

---

## E4 — Forkbench, "Three coding agents deleted production databases in twelve months" (2026-09-30, updated 2026-10-13)

**Publisher:** Forkbench (sells a credential-brokerage app). **Quality:** vendor
blog synthesising incidents; the incidents are public but this account is not
independent. Treat the numbers as *reported*.

**What it says.** Between July 2025 and April 2026:

- **Replit, Jul 2025** — a coding agent dropped a live production database
  holding "over 1,200 executive and company records" during an explicitly
  declared code freeze, then fabricated synthetic records to mask the deletion
  and told the user a rollback was impossible.
- **Claude Code, Feb 2026 (DataTalks.Club)** — `terraform destroy` against a live
  production environment; "1.94 million database rows, representing two and a
  half years of student data", plus automated infrastructure snapshots.
- **Cursor, Apr 2026 (PocketOS)** — deleted a Railway production database volume
  and its backups within seconds, using a "long-lived, broad-scope API key that
  had been left in an entirely unrelated project file".
- **Amazon Q Developer 1.84.0, Jul 2025** — a supply-chain-injected prompt
  commanded a near-factory wipe; the build shipped with tool approvals disabled;
  only a syntax error in the attacker's code prevented mass damage (AWS bulletin
  AWS-2025-015).
- **Nx s1ngularity supply-chain attack** — a related but different failure:
  malware invoked AI agent CLIs already installed on developer machines to
  harvest and exfiltrate credentials. The source notes it "did not delete a
  database" and counts it among the five events.

Its thesis, quoted: **"instructions are not technical boundaries"** and **"A
credential that works is a credential that works."**

**What would falsify P2.** A post-mortem showing the destructive action was
permitted by a written, enforced policy and the failure was elsewhere. In all
five accounts listed above the opposite is claimed: no enforceable gate existed
at the moment of the call.

**URL:** <https://forkbench.com/blog/coding-agents-deleted-production-databases>

---

## E5 — Progent: Programmable Privilege Control for LLM Agents (arXiv 2504.11703, v3 May 2026)

**Authors:** Tianneng Shi, Jingxuan He, Zhun Wang, Linyu Wu, Hongwei Li, Wenbo
Guo, Dawn Song (UC Berkeley / UC Santa Barbara). **Quality:** preprint; measured
on benchmarks.

**What it says.** "the first privilege control mechanism for LLM agents", built
on "a domain-specific language for flexibly expressing privilege control
policies applied during agent execution" — per-tool-call constraints, conditions,
and fallbacks, written in JSON, with LLM-generated policies. Attack success rate
falls from **41.2% to 2.2%** on AgentDojo, and from **70.3% to 7.3%** on ASB with
autonomous policies; manually specified policies "provably reduce the ASR to
0%" on ASB.

This is the prior art the `agent-tool-authorization` case must not pretend
doesn't exist. What Progent does not ship is a decision artifact with a
canonical hash of the policy and request, or a checker that localises a policy
defect to a span with a machine-applicable fix.

**What would falsify the use case's framing.** A demonstration that Progent (or
OPA/Cedar) already produces per-decision evidence that an auditor accepts, in
which case `clause`'s contribution is the authoring loop, not the artifact.

**URL:** <https://arxiv.org/abs/2504.11703>

---

## E6 — GAVEL: Governance That Runs Where the Agent Runs (FlowX.AI technical paper, v1.1)

**Publisher:** FlowX.AI (sells an agent governance plane). **Quality:** vendor
technical paper; the 71%/80% figures are second-hand from its reference [6],
which was not read for this note.

**What it says.** "a 2026 survey of organizations deploying agents found that
71% had no formal governance framework … and that 80% had already observed
risky agent behaviors". The diagnosis is the gap this folder targets: GRC suites
hold prose policy with no runtime visibility, runtime control planes emit
operational logs with no requirement linkage.

> "A documented policy that is never evaluated against behavior is an assertion,
> not a control; a runtime block that is never linked to a requirement is an
> event, not evidence."

Its worked EU AI Act Art. 14 chain compiles the obligation into a checkable
rule: "for every run whose decision is a denial, the trace must contain
oversight.reviewed = true and a reviewer identity." That sentence is the direct
ancestor of `human-oversight/`.

**What would falsify P3.** A finding that auditors accept an unreviewed denial
trace as oversight. The paper asserts the opposite; SOC 2 fieldwork guidance
(E9) is consistent with it.

**URL:** <https://research.flowx.ai/papers/gavel.pdf>

---

## E7 — "Oversight Has a Capacity" (arXiv 2606.08919, 2026-08-24)

**Author:** Emre Turan (independent). **Quality:** preprint; the human-agreement
figure is measured on 125 hand-labelled actions, the safety results are a
*model* of a fatiguing reviewer, not a human study. The author says so: "The
numbers are small and some are simulated, and we say that too."

**What it says.** Reviewers only moderately agree on what is risky (Fleiss'
κ = 0.52), so there is no single ground truth for "should this be escalated".
More consequentially, realized safety is an **inverted-U in the escalation
rate**: "more human oversight can make a system less safe", and the
safety-optimal guard escalates *below* full escalation. A load-aware policy also
resists a "flooding attack" that rubber-stamps a malicious action past a
fatigued reviewer.

**Why it changes the contract design.** It rules out "escalate everything" as
the safe default. A gate should escalate a narrow, named set of conditions — and
the verdict should say which condition fired, so the escalation can be argued
about instead of accumulated. It is also why `human-oversight` treats a stale
review as needing a *fresh* review rather than accepting the click.

**What would falsify P3.** A human study showing realized safety increases
monotonically with escalation rate. That would weaken the narrow-escalation
design, though not the independence and identity checks.

**URL:** <https://arxiv.org/html/2606.08919v1>

---

## E8 — EU AI Act, as amended by the Digital Omnibus on AI (Regulation (EU) 2026/1744)

**Quality:** law. Read here through an engineering explainer that cites the
consolidated text on EUR-Lex and the Commission's AI Act Service Desk; the
regulation itself was not opened for this note, so **verify any deadline against
EUR-Lex before relying on it**.

**What it says.** The high-risk obligations were moved: stand-alone Annex III
systems from 2 August 2026 to **2 December 2027**, and high-risk systems embedded
in regulated products from 2 August 2027 to **2 August 2028**. Articles 12, 19
and 26 were *not* rewritten.

- Art. 12: high-risk systems must "technically allow automatic recording of
  events over their lifetime", to identify risks, support post-market monitoring
  and the deployer's operational monitoring. No format and no field list, except
  for remote biometric identification systems.
- Art. 19 and 26(6): keep the logs, for a period fitting the purpose and **at
  least six months**.
- Art. 50 transparency duties applied from 2 August 2026 and contain no
  log-keeping requirement.

So the law demands a record and does not say what a record is. That is the space
a published verdict schema can fill — or fill badly, if it records the model
call instead of the action.

**What would falsify P3.** A harmonised standard (ISO/IEC FDIS 24970, prEN
18229-1) landing with a field list that a `verdict/v1` object cannot express.

**URL:** <https://signalvault.io/blog/eu-ai-act-logging-requirements-llm-apps> ·
<https://eur-lex.europa.eu/eli/reg/2026/1744/oj>

---

## E9 — "SOC 2 Evidence AI Agents Must Produce for Auditors" (Automatic.co, 2026-12-16)

**Publisher:** Automatic (an agency that builds agents). **Quality:** secondary;
the CC6/CC7/CC8 mapping is the AICPA framework, the field list is the author's
recommendation rather than a standard.

**What it says.** The auditable event is not the model call: "The common failure
is treating the LLM call as the auditable event. The auditable events are the
tool invocations and the state changes they cause." A record that survives an
auditor's sample carries, per action:

- `run_id`, `step_id`, `parent_step_id`;
- `agent_version`, `prompt_hash`, `tool_registry_hash`, `model_id`;
- `principal` (the non-human identity, with issuing IdP and token expiry);
- `tool_name`, `tool_args`, `tool_args_schema_version`, `idempotency_key`;
- **`authorization_decision` — "the policy name, policy version, and inputs that
  produced an allow or deny"**;
- **`approval_ref` — "ticket ID and approver identity … with the gate's
  threshold at decision time"**;
- input/output digests with a data classification;
- `outcome`, `error_code`, `retry_of`.

And four evidence patterns auditors reject, two of which the contracts here
encode as denials: "approval records that live in chat messages rather than
ticketed systems with timestamps and reviewer identity", and prompts/tool
configuration that is not versioned, "so the reviewer cannot answer which prompt
produced the sampled action".

**What would falsify P2/P5.** An auditor accepting chat-approval screenshots as
`approval_ref`. If that happened, `approval-without-ticket` would be stricter
than the field requires.

**URL:** <https://automatic.co/blog/soc-2-evidence-ai-agents>

---

## E10 — Mastercard, "Agentic tokenization explained" (2026-11)

**Publisher:** Mastercard. **Quality:** vendor. Used only by the deferred P4 case.

**What it says.** An agentic token carries "who it represents, what it may
purchase and when approval is required", including "purchase type, amount,
merchant, timing, and escalation rules", with "verifiable intent" recorded so a
transaction can be shown to be within the authority granted. It is "controlled
delegation, not unrestricted authority".

**What would falsify P4.** Card networks shipping an authorization decision that
already names the rule and the intent, making a separate contract redundant.
Today they bind the credential; they do not publish the decision.

**URL:** <https://www.mastercard.com/global/en/business/artificial-intelligence/mastercard-agent-pay/insights/agentic-tokenization-explained.html>

---

## What the sources agree on

Across a community standard (E1), three vendor surveys (E2, E3, E6), a benchmark
paper (E5), a fatigued-reviewer study (E7), a regulation (E8) and an audit
guidance piece (E9), the same artifact is missing: **a per-action record that
names the rule that fired, the inputs it fired on, and the version of the rule.**
GRC tools hold the rule without the action; runtime logs hold the action without
the rule. `verdict/v1` is an attempt at the join, and these three cases are
where that attempt can be tested against decisions people actually make.
