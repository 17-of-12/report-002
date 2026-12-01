# Corrections Log

## 2026-11-25 — E8 sandboxed counterfactual: first gated result voided (replaced by the sandboxed re-run)

**Report-002, section: E8 — the counterfactual.**

**What was measured originally:** the first gated measurement of the case vs withheld
counterfactual on the difficulty-gated fixtures, run with per-episode workspaces as siblings
under one run root and no bound on the agent's filesystem view.

**The result as first made:** case arm wins 15 of 18 paired episodes, p = 0.0005 (two-sided
exact sign test over the pooled non-tied pairs).

**What was wrong:** the control arm was not controlled. An audit of that run found
withheld-arm agents leaving their workspace: at least 2 of 18 withheld episodes are provably
contaminated (one ran the other arm's `./run-tests` and sqlite-dumped the other arm's cases
table, i.e. read the very case the experiment was meant to withhold; a second read another
arm's run root directly). Nothing bounded what the remaining 16 withheld episodes could have
seen. The root cause was structural, not accidental: the case text existed on disk during
withheld episodes (fixture `case.json` files, harness scripts, archived run roots under the
same home tree), and the sandbox boundary did not yet exist.

**The void:** the 15-of-18 / p = 0.0005 result is void and must not be cited. It is recorded
here because the audit that killed it is part of the contribution: an unisolated control arm
is not a control arm.

**How the fix was applied:** every episode now runs inside bubblewrap
(`--die-with-parent --unshare-pid --unshare-ipc`; read-only binds of `/usr /bin /sbin /lib
/lib64 /etc /proc /dev`; tmpfs `/tmp`; the episode workspace as the only writable path,
mounted at `/work` with `HOME` inside it). Four documented additions: the user's python
site-packages bound read-only (pytest lives there, not in `/usr`); the pi agent's own program
files bound read-only; a verbatim copy of the model provider extension into the sandbox home
(without it the agent cannot reach the model under test); `--clearenv` with an explicit
minimal environment so no host variable leaks in. A mandatory sandbox-check episode runs
before any measurement and must show the case file unreachable (`ENOENT`), the home tree
absent, the root filesystem allowlisted, and `/tmp` episode-only. All pre-fix run roots
containing case text were deleted; the session records of the voided run are retained as the
audit trail.

**What replaces it:** the sandboxed measurement in `data/e8-sbx-measure.jsonl` (12 pairs over
the two admitted fixtures, 24 episodes, both arms, interleaved): case arm 12/12 recovered,
median 10.5 steps; withheld arm 6/12, median 26 steps (censored at the 25-call budget);
pooled sign test 12 wins / 0 losses / 0 ties, p = 0.00049. Recompute with
`bin/summarize_e8.py`, which asserts `sandboxed == true` and `contaminated == false` on every
record.

**Known residual risk:** the leak scan is now line-anchored (a rendered block header starts
at column 0; sqlite schema dumps emit unqualified DDL at column 0; the ledger engine's own
source contains the header indented and `CREATE TABLE IF NOT EXISTS` qualified, so reading
the engine source alone is clean). Both directions were verified: a synthetic real leak
still trips the scan; an episode that only read engine source is clean with zero injected
bytes. The first version of the scan false-positived on engine source; that false positive is
documented in the source notes and does not affect any retained result.


## 2026-11-19 — E5 classification pilot table: first-match numbers withdrawn (table rebuilt with the shipped extractor)

**Report-002, section: E5 — the offline evidence (Table 2 of the paper).**

**What was measured originally:** a 5-arm classification table (majority, exact normalised
signature, char-4 TF-IDF on the whole log, char-4 TF-IDF on the signature, dense embeddings
of the signature on a 300M NPU model) in which the embedding arm separated from the lexical
arm decisively: 88.7% vs 75.8% on the random split (a 13-point gap).

**What was wrong:** the signatures in that table were produced by the \emph{first} extractor
variant (first anchored diagnostic line). The extractor was later changed to the terminal-
exception-line variant that ships with the contract, which produces different (longer, more
distinguishing) signatures. The 88.7 / 75.8 cells were measured with the earlier extractor
and do not reproduce under the shipped one: with the shipped extractor the lexical and
embedding arms tie at 71.0% (random) and separate by 4.2 points (temporal, 75.0 vs 70.8,
unadjusted and not significant at n = 48). The method changed after the fact and the old
numbers were left in the table.

**The void:** the 88.7% and 75.8% cells (and any claim that embeddings beat lexical
retrieval on this task) are withdrawn and must not be cited.

**How the fix was applied:** the full table was re-measured with the shipped extractor on the
same corpus, splits and seed (seed 7): 180 labelled failures, 17 classes with at least five
examples, 62 random / 48 temporal test cases. The replacement table is in
`data/e5-corrected.json` and Table 2 of the paper. The re-measurement's own caveat is kept:
it is a pilot (one operator's corpus, one seed), and its consequence for the contract is
that retrieval ships lexical (BM25 + containment floor) with an optional embedding reranker —
the embedding arm is not justified by this data.
