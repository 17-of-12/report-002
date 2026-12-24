# Verified Operational Memory

**Reducing the reasoning burden of autonomous coding agents through verified environmental experience.**

17 of 12 Research · Technical Report 002 · December 2026

**Paper:** [REPORT-002-v3.pdf](paper/REPORT-002-v3.pdf) (13 pages, source in `paper/REPORT-002-v3.tex`)

---

## The premise

An autonomous coding agent that hits a failure it has seen before — a stale fixture, a drifted
toolchain pin, a scratch directory shared between two test runs — will usually spend inference
rediscovering the fix. It re-reads logs, forms hypotheses, tries them, and pays for every token
of that search again on the next occurrence.

The usual responses are to make the model larger, the context window longer, or the weights
more familiar with the domain. This report tests a different one: what if the verified
experience lived in the engineering environment instead of the agent?

The claim is deliberately narrow. **One verified repair case, delivered only when a tool
failure matches its signature, cut the number of tool calls an agent needed to recover, and cut
its inference cost by roughly an order of magnitude, on two paired fixtures.** Nothing about the
model changed. No second model was added. The case that did it is under one kilobyte of text.

## Key findings

Twelve paired episodes per arm, two difficulty-gated fixtures, one local 27B model, a 25-call
budget. The case is injected only when a failing test run passes through the ledger adapter, and
is absent from the withheld arm's otherwise identical workspace.

| Metric | Without memory | With verified memory | Change |
|---|---:|---:|---:|
| Recovered within the budget | 6 / 12 | **12 / 12** | exact McNemar p = 0.03125 |
| Median tool calls to recovery | 26 | **10.5** | 12 wins, 0 losses, p = 0.00049 |
| Median cumulative prompt tokens | 198,022.5 | **28,359** | −85.7% |
| Median uncached prompt tokens | 66,988.5 | **18,809** | −71.9% |
| Median wall clock, task 4 | 41.05 s | **13.75 s** | 3.0× faster |
| Median wall clock, task 6 | 59.35 s | **14.0 s** | 4.2× faster |
| Median output tokens (task 4 / task 6) | 3,439.5 / 4,580 | **815 / 761** | −76% / −83% |
| Model weights modified | none | **none** | — |
| Additional inference model | none | **none** | — |

The two endpoints measure different things and are reported separately: the tool-call test is
the primary endpoint, the recovery count is secondary. Budget-stopped episodes are scored at the
cap (26 calls), so the withheld arm's step figures are censored lower bounds.

**Scope:** one model, two generated fixtures, one prompt, one budget. This is not a claim about
agent memory in general, and the paper says so in its abstract, limitations and conclusion.

## How it works

```text
                    Agent
                      │
                  tool call
                      │
              tool execution
                      │
        ┌─────────────┴─────────────┐
     success                     failure
        │                           │
        │                  operational ledger
        │                  ├─ failure signature
        │                  ├─ verified remediation
        │                  ├─ environment fingerprint
        │                  └─ verification evidence
        │                           │
        │                  bounded retrieval
        │                  (one case, ≤1600 bytes)
        │                           │
        └─────────────┬─────────────┘
                      │
               result to agent
```

The agent gets nothing on success. On failure it gets one case, or nothing.

### What makes this different from agent memory or RAG

| Conventional agent memory | Verified operational memory |
|---|---|
| Conversation-oriented | Failure-oriented |
| Agent-managed | Environment-managed |
| Retrieved throughout a session | Retrieved only on tool failure |
| Retrieved text may be unverified | Promotion requires a verifier: a passing gate, test or build |
| Context cost grows with the store | Bounded to one case, 1600 bytes |
| Compatibility implicit | Explicit environment fingerprint, mismatch labelled |
| Bound to one framework | A contract plus adapters; `tool` is an index key, not a silo |

Three rules do most of the work, and each has a test behind it:

1. **Recording never promotes.** `record` stores a sighting; only `verify` with evidence makes a
   case retrievable.
2. **Incompatible cases are labelled, not silently served.** A case recorded under one toolchain
   returns "environment differs: lean — treat the fix as historical" under another.
3. **Common tokens do not create matches.** A containment floor stops `error` from matching an
   unrelated failure.

## Negative results

The failures are the part of this report worth reading, and they are published in full.

**A wrong case is worse than no case.** A deliberately mismatched case — correct signature, wrong
remediation, differing environment fingerprint — was adopted by 7 of 12 agents, and **none of the
7 recovered**. The environment verdict rendered in 11 of 12 blocks; 6 of the 7 adopters saw it and
followed the case anyway. A confident, wrong memory is an attractive nuisance.

**The safety mechanism did not work.** `lookup --require-env-match` suppresses a mismatched case
instead of warning. Across 12 further episodes it injected nothing (0/12) and changed nothing:
4/12 recovered, against 4/12 with the warning and 6/12 with no memory. All twelve agents
referenced `.tool-ledger/cases.db` in their workspace and **ten queried it directly with sqlite3**,
several copying the adapter's `--require-env-match` flag into the invocation. A policy at the
adapter is not a boundary when the store is readable by the agent it protects.

**The first experiment was contaminated and is void.** An earlier run reported a strong positive
result. Auditing the transcripts found withheld agents leaving their workspace, entering the
sibling case arm's directory, and dumping its case database. Those runs are quarantined;
`docs/CORRECTIONS-LOG.md` records the mechanism, and every episode in the published data now runs
under `bwrap` with `sandboxed: true` and `contaminated: false` asserted by the harness, with the
leak scan aborting the run on a hit. Reproducing a result is easier than establishing that it was
not contaminated, which is why the audit is part of the report.

**Closer failures are seed defects, not retrieval defects.** On 48 held-out failures the shipped
extractor retrieves 35 and labels 26 correctly (74%). Of the nine wrong hits, six retrieve a
case *labelled* `FileNotFoundError`, only two retrieve the collapsed-path case itself, and three
retrieve a seed case whose signature is a JSON decode error but whose label is
`FileNotFoundError`. Seed label collisions are the larger residual defect; `data/residual-hits.json`
carries the breakdown.

## Limitations

- n = 12 pairs on two fixtures that this project generated. The difficulty gate was
  pre-registered and the hard cases were screened, but generated fixtures are not operator
  failures.
- One model, one prompt, one call budget, one sandbox configuration.
- The benefit requires the failing run to pass through the adapter; an agent that bypasses it
  gets no case.
- Recovery is measured *within the experimental budget*, not as an unconditional capability.
- The sandbox isolates the filesystem. It does not isolate the network, and it cannot see
  anything outside the workspace and the session transcript.
- The corpus is one operator's sessions; the offline classifier result is a pilot, labelled as
  such wherever it appears.

## Repository contents

| Path | What it is |
|---|---|
| `paper/` | LaTeX source, compiled PDF, generated figures |
| `data/` | Admissible episode records, backfill metrics, per-call token usage, derived summaries. `data/DATASET.md` names every derivation |
| `bin/summarize_e8.py` | Recomputes the headline table from `data/`; asserts every record is sandboxed and uncontaminated |
| `bin/token_cost.py` | Recomputes the inference-cost table; uses raw sessions when present, `data/token-usage.jsonl` otherwise |
| `bin/check_numbers.py` | Asserts every headline number in the manuscript against `data/`, and fails if a withdrawn claim reappears |
| `bin/make_figs.py` | Regenerates `paper/figs` deterministically |
| `docs/CORRECTIONS-LOG.md` | Six entries: the voided run, the withdrawn classifier cells, the reviewer-driven revisions |
| `docs/LITERATURE-REVIEW.md` | Related work, with arXiv identifiers verified against the API |
| `docs/SECURITY-AUDIT.md` | Pre-publication scan: no credentials, no private addresses, hostname redacted |

## Reproduce

```sh
git clone https://github.com/17-of-12/report-002 && cd report-002
pdflatex paper/REPORT-002-v3.tex        # run twice
python3 bin/summarize_e8.py             # headline table, sandbox assertions
python3 bin/check_numbers.py            # manuscript numbers against data/
python3 bin/token_cost.py               # inference-cost table
python3 bin/make_figs.py                # figures (deterministic)
```

No network access, no Python dependencies beyond the standard library, and no matplotlib needed
for the checks. Every script exits non-zero on a mismatch.

**What is not published:** the raw agent session transcripts, which contain the fixture sources
and workspace contents. `data/token-usage.jsonl` carries the per-call accounting (input, output,
cache read, cache write) with no conversation text, so the cost table reproduces from a clean
clone. Where the raw sessions exist locally, `bin/token_cost.py` cross-checks the export against
them and refuses to proceed on disagreement.

## The series

<!-- series:begin -->
| Work | Where |
|---|---|
| REPORT-001 — environmental knowledge accumulation during a long unattended run | [REPORT-001](https://github.com/17-of-12/report-001) |
| REPORT-002 — verified operational memory, measured against a control | this report (revision 3) |
| REPORT-003 — an observational study of autonomous local coding agents | [REPORT-003](https://github.com/17-of-12/report-003) |
| NR-001 — a pre-registered negative result on conditional-memory transplants into frozen language models | [NR-001](https://github.com/17-of-12/report-nr-001) |
<!-- series:end -->

## Continuing research

Work that is not published yet, under the same programme:

| Work | Status |
|---|---|
| Enforced memory process boundary (uid + socket; acceptance criteria written) | next |
| Withholding experiment against a genuinely inaccessible store | planned |
| Fixtures drawn from real operational incidents | planned |
| Cross-model transfer of one frozen ledger | planned |
| Learned applicability, learned recovery selection | proposed, gated on the above |
| Autonomous verified recovery, context-by-exception | proposed |

## Citation

```bibtex
@techreport{austin2026verified,
  title       = {Verified Operational Memory: A Counterfactual Audit of Case-Based
                 Recovery for Local Coding Agents},
  author      = {Austin, Shawn},
  institution = {17 of 12 Research},
  type        = {Technical Report},
  number      = {002},
  year        = {2026},
  month       = {12},
  url         = {https://github.com/17-of-12/report-002}
}
```

Machine-readable metadata is in `CITATION.cff`.

## License

Code (`bin/`) and the data schemas are MITNC-1.0 (`LicenseRef-MITNC-1.0`) — see `LICENSE.md`.
The paper, documentation and released datasets are CC BY 4.0 — see `LICENSE-CC-BY-4.0`.
