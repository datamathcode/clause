# Agentic programming languages: the published frontier (as of December 2026)

Research note for `datamathcode/clause`, compiled 2026-12-28 from the live
catalogue, the arXiv API, and primary pages.[1]

## 1. The field exists, is crowded, and is months old

An 83-project community catalogue of languages designed for AI agents to write
was last refreshed on 26 December 2026.[1] It admits a language only when its
designers explicitly target models as the primary author — through token-friendly
syntax, checkable contracts, coordination primitives, or typed effects for model
calls.[1] The earliest entries date from February 2026 and the newest from
December 2026, so the field appeared while clause was being designed.[1][2]

The term is overloaded in the literature. "AI agentic programming" in the 2026
survey means agents *doing* software engineering, not languages designed for
agents to write.[29] The nearest academic line is agent-native programming: Jac
adds typed `by llm()` model operations, object-spatial workflow structure and
`visit ... by llm()` routing to a Python superset.[12] Jac reports 1.8–8.7× less
AI-integration code than the OpenAI SDK across five benchmarks and five
baselines.[12]

## 2. Three camps, and the argument between them

The field's own taxonomy splits into three camps that disagree on what the
problem is.[1][2]

- **Syntactic** — the problem is representation: strip ambiguity at the token
  level.[2] Examples include X07 (JSON ASTs edited by JSON patches), NERD
  (English keywords instead of operators), Magpie (SSA form as the surface
  syntax) and Laze (a minimal indentation syntax compiling to C).[2]
- **Verification** — the problem is semantic: the model may be wrong, it must be
  checkable.[1] It is the crowded camp and includes Vera, Aver, Thermite,
  Rattle, Blood, AILANG, MoonBit and Zero.[1][2]
- **Orchestration** — it is not a language problem at all, but how agents are
  sequenced, sandboxed, audited and approved.[1] Its academic entries are Pel
  and Quasar, with Boruna, Hot and Plumbing alongside.[1][2]
- One entry inverts the camp's own diagnosis: Prove uses verification to make a
  language *resistant* to AI generation and forbids training use in its
  licence.[1][2]

## 3. What the verification camp actually bet on

- **Vera** (v0.2.6, 29 October 2026) makes `requires`, `ensures` and `effects`
  mandatory on every function.[3] It discharges obligations with Z3 in three
  tiers and degrades to a runtime check when the solver cannot decide.[3] It
  bans parameter names in favour of De Bruijn slot references such as `@Int.0`,
  and makes LLM inference a typed `<Inference>` effect.[3] It ships 218 tagged
  releases and stable error codes with a rationale, a fix hint and a spec
  reference.[3] Its JSON registries (`vera builtins`, `vera effects`, `vera
  errors`) let an agent enumerate the language rather than infer it.[3] Its own
  VeraBench reports 98.7% solved against Python's 96.7% and TypeScript's
  99.7%.[3] Those numbers are author-run, from a single skill file in context,
  with one run per model on a saturated benchmark — caveats the project prints
  itself.[3]
- **Zero** (Vercel Labs, May 2026) attacks the diagnostic channel instead of the
  semantics.[5] Diagnostics carry stable codes such as `NAM003`, and `zero fix
  --plan --json` returns a typed repair plan an agent applies rather than
  infers.[5] `zero skills get zero --full` returns guidance pinned to the
  installed compiler version.[5]
- **Blood** (Anomaly, v0.0.19, 22 December 2026) puts failures and services in
  the signature (`needs`, `fails`) and lets a test swap the implementations it
  `provide`s.[7] It adds refinement types with exhaustive matches that need no
  fallback arm, property tests with shrinking, and a model-checking library that
  reports `Proved` only when every state was covered.[7] Its AGENTS.md requires
  syntax, formatting and diagnostic changes to be tested on agent evals.[7]
- **Rattle** (Anthropic, 17 December 2026, research preview) writes contracts
  and proofs in AnTT, a dependently typed proof assistant, and verifies them
  down to an x86-64 Linux executable.[6] Types are linear by default, and proofs
  may not contain holes or add axioms.[6] The README says the project is not
  maintained and accepts no contributions.[6]
- **Thermite** grades partial proof rather than hiding it: every obligation gets
  an assurance level from L0 (trust escape) to L4 (checked reconstruction).[10]
  A timeout may downgrade an obligation, but a counterexample never does.[10] It
  probes contracts for vacuity and mutation survival, and supports typed holes
  through `forge goal` and `forge fill`.[10]
- **Jacquard** makes inferred effect rows the authority the runtime grants.[11]
  It hashes the canonical resolved structure of every definition, so a reformat
  is not a change, `jac diff` reports semantic change, and an approval can name
  an exact hash.[11]
- **AILANG** carves effects into `IO`, `FS`, `Net`, `Clock` and `AI`, granted
  per run at the CLI with `--caps`.[8] It has no loops at all, and is written and
  maintained by its own agents.[8] Its public dashboard benchmarks 33 tasks
  across 8 models in zero-shot, self-repair and full-agentic modes on every
  release.[8]
- **MoonBit** is the only entry with peer-reviewed results: an ICSE 2024 paper
  on a real-time semantics-aware token sampler that prunes ill-typed
  continuations during generation.[9] It has three years of tooling, four
  backends, a package registry, and a `declare` keyword for intent.[9]
- **Mog** documents a full spec that fits in 3,200 tokens, with flat operators
  and capability-declared I/O.[4] Its first version was written by a coding
  agent in one three-week session.[4]

## 4. Academic results that bear on a language like clause

- **Compiler feedback is the best-evidenced lever.** Trellis adds incremental
  compiler feedback with rollback-based search to an agent loop and reports
  +13% compilation rate and +11% test pass rate at comparable token cost.[13]
  Earlier work found self-repair gains modest once cost is counted, and
  bottlenecked by feedback quality.[19] A 2026 replication over seven models
  reports +4.9–17.1 points on HumanEval and +16–30 on MBPP across five attempts,
  concentrated in the first two rounds, with assertion errors hardest to
  repair.[18]
- **Constraining generation is double-edged.** Type-constrained decoding halves
  compile errors and improves functional correctness on HumanEval and MBPP.[14]
  An incomplete constrainer can instead cut functional correctness by up to 81%,
  while a complete one improves it by up to 54%.[15] A taxonomy of constraint
  types finds much of the reported harm is a prompting and output-format
  artefact, and that validity constraints help.[16] Type enforcement over LLM
  functions in declarative SQL bought 7% accuracy and 53% latency over
  post-hoc orchestration in one study.[17] For very low-resource languages, the
  successful recipe is an LLM-known intermediate language plus a compiler that
  repairs into the target, not a new grammar.[20]
- **Policy languages.** An LLM pipeline from natural-language access policy to
  Rego reports a 95.3% compile rate and 82.2%/98.9% positive/negative test
  pass.[21] Formal-logic policy with an answer-set solver beats policy-as-prompt
  and policy-as-code in most cases with about 10× fewer tokens, and is robust to
  input perturbation.[22] Policy-as-prompt compiles a policy tree into
  prompt-based runtime classifiers.[23] SARC puts constraints into the agent
  loop at four enforcement sites: pre-action gate, action-time monitor,
  post-action auditor and escalation router.[24]
- **Contracts and proofs.** When verification fails, Wick synthesises a
  refinement contract that would make it pass.[26] LLM agents can now mechanise
  type-system metatheory: four of five agents solved at least 90 of 100 PL-Bench
  tasks.[25]
- **Measurement.** A survey of 146 papers (325 experiments) found the exact
  harness version reported for only 15 experiments and calls for a reference
  harness.[27] MultiPL-E shows model performance falls sharply for low-resource
  languages.[30] CodeAct established that executable code is a better action
  space for agents than JSON or text.[28]
- **Practitioner positions.** Ronacher (February 2026) argues for no LSP
  dependency, braces over whitespace, explicit but auto-propagated effects,
  results over exceptions, diff-stable syntax and mechanical fixing of lint
  failures.[31] Kiran (June 2025) puts the cost side: everything is easier in
  Python, the opportunity cost of a DSL has doubled, and the ways out are a
  Python bridge, a formal–informal bridge, or design for verified synthesis.[32]
  Morph is a Lean 4 formalisation of an agentic language's type system,
  capabilities and process algebra — a specification, not a compiler.[33]

## 5. What is already table stakes (do not re-invent these)

- JSON diagnostics with stable codes, rationale, fix hint and spec reference.[3]
- Typed repair plans emitted by the compiler.[5]
- Agent-facing reference files (`SKILL.md`, `AGENTS.md`, `llms.txt`) and an MCP
  server.[3][8]
- Version-matched skill documents that are drift-checked against the
  compiler.[5][10]
- Canonical printing, content-addressed definitions, semantic diff and
  approval-by-hash.[11]
- Mandatory per-function contracts with effect rows and capability grants.[3][10][8]
- Typed holes with goal inspection and filling.[10]
- A total, loop-free, deterministic core.[8]
- Alternative surfaces: JSON AST patches, English keywords, SSA surface.[2]
- Author-run benchmarks with public dashboards.[3][8]

Clause already holds several of these by construction: total, deterministic
evaluation, exhaustive `match`, refinement types, a structured `diag/v1` array
with a machine-applicable `fix`, cascade suppression and a one-page
reference.[unverified] It has no canonical identity, no typed repair plan beyond
`fix`, no typed holes, no emitted registry and no published benchmark.[unverified]

## 6. The gaps nobody in the catalogue fills

*Status at v0.1.0 (2026-12-30).* clause fills the first gap — every verdict
carries a `verdict/v1` `proof` block (contract, grammar version,
`contract_sha256`, `request_sha256`, checker version) — and publishes the second:
`eval/defects.py` measures defect detection (16 injected defects; the checker
rejects 3 structurally with zero fixtures, the fixture suite catches 12 in both
arms, 1 is caught by nothing). The third is half done: the registry is emitted by
the compiler (`clause reference --json`, `clause errors --json`) and a decision's
reasons use the contract's own clause slugs, but compile diagnostics remain
`E`/`D`/`W` codes. The fourth is open. Each claim, its current evidence and what
would falsify it are tracked in [`GAPS.md`](GAPS.md); priority is G4
(perturbation), then G1's drift experiment, then G3's second half, then G2's
scale.

- **A verdict as a proof object.** Every entry read here checks *code*; none
  produces a decision artifact that names the rule that fired, the evidence it
  used, and the contract version it came from.[unverified] A decision language
  that emits `{clause, text, evidence}` plus a content hash is a different output
  class from a compiler that says "your program type-checks".[unverified]
- **A defect-detection score.** The field publishes solved-rate benchmarks, both
  author-run and saturated.[3][8] No entry reviewed publishes a mutation or
  defect-detection number: how many injected semantic defects the checker
  rejects before any test runs.[unverified] That is the metric an agent-language
  claim actually needs.[unverified]
- **Self-description in the decision's own vocabulary.** Registries an agent can
  enumerate exist (`vera errors`, `zero explain`).[3][5] None is a contract
  language whose diagnostic ids are the contract's own clause identifiers.[unverified]
- **Evidence under perturbation.** Only the policy-logic line measures
  robustness to input perturbation.[22] Nothing measures whether an agent that
  edits a contract keeps previously proven verdicts.[unverified]

## 7. Recommendations for clause

- **Do not compete on proof strength.** Rattle, Vera and Thermite own
  Z3/Lean-shaped verification, and a Python checker cannot win that race.[3][6][10]
- **Compete on the decision artifact.** Put a content hash of the contract and
  of the request in every verdict, and keep clause ids as the stable names of
  reasons — Jacquard's identity idea applied to decisions.[11][unverified]
- **Adopt canonical form and semantic diff** (`clause fmt`, `clause diff`) so an
  approval can name a hash.[11]
- **Emit the agent reference from the compiler** (`clause reference --json`,
  `clause errors --json`), version-matched, with a token-budget gate as Thermite
  does.[10][5]
- **Typed holes and `check --fix`** — treat a partial program as a first-class
  state, and turn the existing `fix` payload into an applied repair plan.[10][5]
- **Publish the missing benchmark**: mutation detection, malformed-input
  fixtures and turns per defect, with harness and n reported.[27]
- **Keep the tolerance list empirical** — Blood's rule that grammar and
  diagnostics changes are tested on agent evals is how clause's last three fixes
  were chosen.[7]

## 8. Limits of this review

The catalogue is community-edited and its entries are self-reported.[1] Except
for MoonBit's ICSE paper, the language numbers quoted above are author-run and
not independently reproduced.[3][8][9] About ten of the 83 detail pages were
read; the rest are known only through the catalogue's one-line descriptions.[1]
The arXiv sweep was keyword-driven and relevance-sorted, not exhaustive.[unverified]
All figures are as published, not re-run.[unverified]

<!-- sources appended below -->
## Sources

[1] https://agentlanguages.dev — agentlanguages.dev — Programming languages designed for AI agents to write
[2] https://negroniventurestudios.com/2026/05/20/three-camps-alike-in-dignity — Three camps alike in dignity — Negroni Venture Studios
[3] https://agentlanguages.dev/languages/vera — Vera — agentlanguages.dev
[4] https://agentlanguages.dev/languages/mog — Mog — agentlanguages.dev
[5] https://agentlanguages.dev/languages/zero — Zero — agentlanguages.dev
[6] https://agentlanguages.dev/languages/rattle — Rattle — agentlanguages.dev
[7] https://agentlanguages.dev/languages/blood — Blood — agentlanguages.dev
[8] https://agentlanguages.dev/languages/ailang — AILANG — agentlanguages.dev
[9] https://agentlanguages.dev/languages/moonbit — MoonBit — agentlanguages.dev
[10] https://agentlanguages.dev/languages/thermite — Thermite — agentlanguages.dev
[11] https://agentlanguages.dev/languages/jacquard — Jacquard — agentlanguages.dev
[12] https://arxiv.org/abs/2611.21298 — Agent-Native by Design: A Programming Language for Agentic Applications (Jac)
[13] https://arxiv.org/abs/2605.15238 — Trellis: Bringing Compiler-Guided Repair into Agentic Code Generation
[14] https://arxiv.org/abs/2504.09246 — Type-Constrained Code Generation with Language Models
[15] https://arxiv.org/abs/2606.21619 — When Constraints Backfire: Alignment and Incompleteness Bias in Code Generation
[16] https://arxiv.org/abs/2610.35328 — Constrained Decoding: Harmful or Beneficial? Revisiting Its Impact on LLM Performance
[17] https://arxiv.org/abs/2509.20208 — Play by the Type Rules: Inferring Constraints for LLM Functions in Declarative Programs
[18] https://arxiv.org/abs/2604.10508 — How Many Tries Does It Take? Iterative Self-Repair in LLM Code Generation
[19] https://arxiv.org/abs/2306.09896 — Is Self-Repair a Silver Bullet for Code Generation?
[20] https://arxiv.org/abs/2406.03636 — Synthetic Programming Elicitation for Text-to-Code in Very Low-Resource Programming and Formal Languages
[21] https://arxiv.org/abs/2603.15799 — Prose2Policy (P2P): A Practical LLM Pipeline for Translating Natural-Language Access Policies into Executable Rego
[22] https://arxiv.org/abs/2608.11905 — Policy-as-logic for robust reasoning over rules
[23] https://arxiv.org/abs/2509.23994 — Policy-as-Prompt: Turning AI Governance Rules into Guardrails for AI Agents
[24] https://arxiv.org/abs/2605.07728 — SARC: A Governance-by-Architecture Framework for Agentic AI Systems
[25] https://arxiv.org/abs/2612.24169 — PL-Bench: Can LLM Agents Construct Mechanized Proofs of Type System Metatheory?
[26] https://arxiv.org/abs/2612.36265 — Polarized Contract Synthesis (Wick)
[27] https://arxiv.org/abs/2610.35348 — Toward Evidence-Based Agentic Software Engineering
[28] https://arxiv.org/abs/2402.01030 — Executable Code Actions Elicit Better LLM Agents (CodeAct)
[29] https://arxiv.org/abs/2508.11126 — AI Agentic Programming: A Survey of Techniques, Challenges, and Opportunities
[30] https://arxiv.org/abs/2208.08227 — MultiPL-E: A Scalable and Extensible Approach to Benchmarking Neural Code Generation
[31] https://lucumr.pocoo.org/2026/2/9/a-language-for-agents — A Language For Agents — Armin Ronacher
[32] https://kirancodes.me/posts/log-lang-design-llms.html — Programming Language Design in the Era of LLMs: A Return to Mediocrity?
[33] https://github.com/WyattAu/morph — WyattAu/morph — specification for an agentic programming language (Lean 4)
