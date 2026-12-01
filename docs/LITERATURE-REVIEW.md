# Literature Review — Report 002

Related-work record for `paper/REPORT-002-v1.tex`. Every arXiv work below was verified by
identifier against the arXiv API (`https://export.arxiv.org/api/query?id_list=<id>`) on
**1 December 2026**: the identifier resolves, and the title, authors, date and abstract were
read at that time (the abstracts quoted below are the abstracts as returned by that lookup,
lightly abridged). Claims taken from the notes rather than the abstract are flagged as such.

## 1. ToolAtlas (arXiv:2607.11126, 2026)

**Title:** ToolAtlas: Learning Once, Reusing Everywhere with Tool-Side Memory
**Authors:** Yue Fang, Zhibang Yang, Fangkai Yang, Xiaoting Qin, Liqun Li, Qingwei Lin
**Published:** 2026-07-13

**Abstract (abridged):** LLM agents rely on tools served by shared providers; existing
approaches improve tool use on the agent side (parameter updates, prompt refinement,
agent-side memory), "making tool knowledge difficult to share and limited to behaviors
observed in past tasks. We argue that reusable tool knowledge should instead be maintained
by the tool provider." ToolAtlas is "a graph-based framework that builds a persistent
provider-side tool memory of tool capabilities, failure boundaries, and cross-tool
compositions through execution-verified probing," queried at inference time "via adaptive
graph traversal." Across two MCP-based benchmarks spanning eight services it outperforms
tool-side optimization and agent-side memory baselines "by up to 21.61% in pass@1 and 18.61%
in pass@4," and the memory transfers across environment instances and frameworks without
retraining.

**Claim taken in the paper:** the provider-side, execution-verified framing and the up-to-
21.61% pass@1 figure over two MCP benchmarks. The ledger contract positions itself as the
operator-side instance of the same idea (one project's cases, at tool boundaries, on the
matching failure, verification- and fingerprint-gated), not a competing provider-side
system.

## 2. ExpG (arXiv:2608.03403, 2026)

**Title:** Towards Robust Tool Use in Agents via Experience-Driven Adaptive Guidance
**Authors:** Can Wang, Haoran Chen, Li Yu, Ding Hao, Bohai Zhao, Zhaoyang Liu
**Published:** 2026-08-04

**Abstract (abridged):** ExpG "builds and refines adaptive guidance capturing each tool's
capability boundaries and best practices" in three phases: (1) experience acquisition —
analyzing tool invocation quality from historical execution trajectories through multi-
aspect attribution; (2) experience distillation — filtering unhelpful experiences,
selecting representative ones by an equivalence-class-based method, and summarizing them
into generalizable guidance; (3) experience reuse — applying the guidance adaptively during
future task solving. Consistent improvements across tool selection, tool calling and
response generation; smaller agents outperform larger memoryless ones.

**Claim taken in the paper:** the distillation-from-trajectories approach to per-tool
guidance. The ledger differs in unit and gating: its cases are single verified failures
(not distilled summaries), and only verified, fingerprinted cases are retrievable.

## 3. ReMe (arXiv:2512.10696, 2025)

**Title:** Remember Me, Refine Me: A Dynamic Procedural Memory Framework for
Experience-Driven Agent Evolution
**Authors:** Zouying Cao, Jiaji Deng, Li Yu, Weikang Zhou, Zhaoyang Liu, Bolin Ding
**Published:** 2025-12-11

**Abstract (abridged):** procedural memory lets agents internalize "how-to" knowledge, but
existing frameworks suffer from "passive accumulation" (static append-only archives). ReMe
innovates across the memory lifecycle via three mechanisms: (1) multi-faceted distillation
(recognizing success patterns, analyzing failure triggers, generating comparative
insights); (2) context-adaptive reuse (tailoring historical insights to new contexts via
scenario-aware indexing); (3) utility-based refinement (autonomously adding valid memories
and pruning outdated ones). On BFCL-V3 and AppWorld it sets a new state of the art in agent
memory; Qwen3-8B with ReMe outperforms memoryless Qwen3-14B.

**Claim taken in the paper:** the utility-based pruning of outdated memories — the same
instinct as the contract's \tw{stale}/\tw{superseded} statuses, except the contract gates
on an environment fingerprint and a deterministic verification signal instead of a learned
utility. The companion notes also flag ReMe's runnable-memory baseline as the missing
ablation for this report (named in the paper, not run); that flag is from the notes, not
the abstract.

## 4. The Constraint Tax (arXiv:2605.26128, 2026)

**Title:** The Constraint Tax: Measuring Validity-Correctness Tradeoffs in Structured
Outputs for Small Language Models
**Authors:** Jaideep Ray
**Published:** 2026-05-20

**Abstract (abridged):** a measurement protocol for isolating the answer and executable-
accuracy loss caused by structured-output constraints at fixed model, task distribution and
problem instances. Across 15,000 commodity-GPU generations with Qwen2.5-0.5B, Qwen2.5-1.5B
and SmolLM2-1.7B, hard answer-only schema decoding "raises schema validity from 61.5% to
100.0%, but lowers answer accuracy from 19.7% to 11.0% and increases wrong-valid-schema
outputs from 49.5% to 88.9%." On a deterministic calendar tool-call task, Qwen2.5-1.5B
achieves 91.5% executable accuracy with prompt-only JSON but 48.0% under the same hard
tool-call schema, both 100% schema-valid: "the error is semantic, not structural."

**Claim taken in the paper:** the confound it creates for "a constrained small model
triages failures well" — which is why the offline work in the paper is deliberately
model-free (deterministic extractor plus lexical retrieval) and the schema-constrained
triage arm is reported in the companion notes as operational comparison only.

## 5. Context Compression Cost (arXiv:2608.16370, 2026)

**Title:** What Does Context Compression Cost an Agent? Interaction Costs Unrevealed by
Task-Completion Metrics
**Authors:** Shuyu Liu
**Published:** 2026-08-17

**Abstract (abridged):** a controlled runtime measurement protocol for reacquisition cost in
a bounded-horizon tool-using agent (deterministic planning environment, fixed 24-turn
horizon), varying compression severity, comparing dropping vs fact-preserving operators,
restoring dropped state through controlled oracle interventions, and decomposing tool calls
into retrieval and execution. Three models across two task regimes: "retrieval calls
increase in all six model-regime comparisons and account for almost all added interaction;
five of six remain significant after Holm correction," while completion changes are not
significant at the prespecified 5x point (DeepSeek drops only at 10x; GPT-5.5: completion
80% to 85%, p = 1.0, while retrieval rises 21.0 to 63.9 calls, p = .002).

**Claim taken in the paper:** the paper's "steps saved" is an operational instantiation of
this re-acquisition metric — the reacquisition of a known fix, measured in the agent's own
call budget; the novelty claim is the instantiation plus the verification gate, not the
metric.

## 6. CompAct-Bench (arXiv:2611.25673, 2026)

**Title:** CompAct-Bench: A Benchmark for Working-Context Compaction in Long-Horizon Agent
Tasks
**Authors:** Jiayi Chen, Lizhe Chen, Yujia Chen, Shihan Dou, Ming Zhang, Chendi Ge
**Published:** 2026-11-19

**Abstract (abridged):** a benchmark for evaluating working-context compaction through its
downstream effect on agent task completion. Starting from successful agent trajectories,
compaction boundaries are inserted at different stages of execution, the preceding working
context is compressed with the model under evaluation, and the same executor continues the
original task; compactors are compared under controlled retention ratios via a lightweight
iterative ratio-adjustment procedure. Covers information-seeking, software-engineering and
workspace-oriented tasks (BrowseComp, SWE-bench, an internal CompanyBench). Compaction
remains highly lossy even for frontier models, with failures caused by omitted information
and by distorted task state.

**Claim taken in the paper:** it is the pressure setting the injection design is built for —
a bounded 1600-byte block delivered only on failure, near-zero context cost on success.

## 7. TACO (arXiv:2606.30251, 2026)

**Title:** TACO: Tool-Augmented Credit Optimization for Agentic Tool Use
**Authors:** Mingkuan Feng, Jinyang Wu, Hao Gu, Fangrui Lv, Ruihan Jin, Chuyuan Zhang,
Zhengqi Wen, Jianhua Tao
**Published:** 2026-06-29

**Abstract (abridged):** agentic multimodal models operate on images via code and reason
over the returned view (fine-grained visual question answering); code operations can be
useful, redundant, or misleading, and outcome-only rewards cannot distinguish these cases.
TACO is "a GRPO variant for code-tool agents built on two coupled advantage channels," the
first being the Differential Answer-Probe Reward (DAPR): "a self-supervised, judge-free
tool-contribution advantage that credits each tool call by its own effect on answering
correctly. Probe tokens inserted into the model's reasoning elicit its predictions with and
without the tool, and the difference in outcome reward is taken as the call's value."

**Claim taken in the paper:** TACO assigns per-tool-call credit at \emph{training} time via
differential probing (GRPO, code-tool agents on visual QA); the ledger assigns value to
tool \emph{results} at inference time. The two are complementary, not competing. (TACO's
identifier was resolved during this verification pass; the companion notes cite it for the
per-tool-call credit-assignment framing.)

## 8. Kolodner — Case-Based Reasoning (book, 1993)

**Cited as:** K. J. Kolodner. Case-Based Reasoning. Morgan Kaufmann, 1993.
**Claim taken in the paper:** the retrieve–reuse–retain–revise cycle, as the methodological
lineage the contract makes typed, gated and bounded ("retain" is a verification act;
"reuse" is a 1600-byte block with a named environment verdict). Not an arXiv work; no
identifier verification applies.

---

### Verification record

| id | title (as resolved) | authors (first author) | resolved | date verified |
|---|---|---|---|---|
| 2607.11126 | ToolAtlas: Learning Once, Reusing Everywhere with Tool-Side Memory | Yue Fang | yes | 2026-12-01 |
| 2608.03403 | Towards Robust Tool Use in Agents via Experience-Driven Adaptive Guidance | Can Wang | yes | 2026-12-01 |
| 2512.10696 | Remember Me, Refine Me: A Dynamic Procedural Memory Framework for Experience-Driven Agent Evolution | Zouying Cao | yes | 2026-12-01 |
| 2605.26128 | The Constraint Tax: Measuring Validity-Correctness Tradeoffs in Structured Outputs for Small Language Models | Jaideep Ray | yes | 2026-12-01 |
| 2608.16370 | What Does Context Compression Cost an Agent? Interaction Costs Unrevealed by Task-Completion Metrics | Shuyu Liu | yes | 2026-12-01 |
| 2611.25673 | CompAct-Bench: A Benchmark for Working-Context Compaction in Long-Horizon Agent Tasks | Jiayi Chen | yes | 2026-12-01 |
| 2606.30251 | TACO: Tool-Augmented Credit Optimization for Agentic Tool Use | Mingkuan Feng | yes | 2026-12-01 |

All seven arXiv identifiers resolved via `export.arxiv.org/api/query` on 2026-12-01; none
was cited on the strength of the notes alone without a resolving lookup.
