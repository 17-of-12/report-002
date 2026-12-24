# AGENTS.md — REPORT-002: Verified Operational Memory

verified operational memory, measured against a control

You are in a 17 of 12 Research publication repository. Read this file before acting; it exists
so that an agent can use the work without a research phase and without inheriting a defect.

<!-- series-facts:begin -->
work: REPORT-002 (report-002), revision 3, published 2026-12-01
series: 17 of 12 Research, 4 works, registry github.com/17-of-12/series
gate: published; check it with `research-gate check .` (install: pip install "research-gate @ git+https://github.com/17-of-12/research-gate@main")
gate in CI: yes
dispatch: read the agent-dispatch skill in the user's skills tree before handing work to a subagent — recon, paths, checkpoints that write, anti-gaming rules
<!-- series-facts:end -->

## What is here

| path | what it is | take it? |
|---|---|---|
| `paper/` | the typeset report and its LaTeX source | yes — cite it |
| `data/` | the registries that make the report machine-checkable | yes — they are the evidence |
| `docs/CORRECTIONS-LOG.md` | every retraction and correction, with reasons | yes — read before quoting a number |
| `gate.json` | the manifest naming this publication's registries | yes — it is the entry point |
| `README.md` | for a human: what was found and what was not | start here |

## How to check it yourself

```bash
python -m pip install "research-gate @ git+https://github.com/17-of-12/research-gate@main"
research-gate check .        # 0 clean, 1 blocking defect, 2 manifest error
research-gate coverage .     # the items a reader still has to judge
```

`check` recomputes every registered number from a hashed receipt, matches every table cell and
prose number to a measurement, and verifies the release manifest. It does not establish that the
experiment happened, that the interpretation is right, or that the result reproduces — see
`docs/LIMITS.md` in research-gate for what a green run does and does not mean.

## What to be careful with

- **The findings are part of the artefact.** If `GATE-FINDINGS.md` or the corrections log names
  an open defect, do not quote the affected number without reading it. A method can be sound
  while a figure in it is not.
- **Numbers are registered, not typed.** If you need a number, take it from `data/` or the
  paper, and cite the measurement id; do not retype it into your own document without pinning
  where it came from.
- **The publication is a record, not a draft.** Corrections are appended with a reason; nothing
  is silently rewritten.

## Licence and citation

Code is MITNC-1.0, prose and data are CC BY 4.0 unless the repository says otherwise; see `LICENSE`
and `NOTICE.md`. Cite with `CITATION.cff`. The work is independent research: not
university-sponsored, not peer reviewed.
