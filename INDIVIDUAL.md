# CDT501 individual submission: executable Layer 2

This repository is a self-contained snapshot for the individual report
**“Budgeted Mutation Testing Against Edited Test Suites: An Individual Study of
Layer 2 in an Independent Patch-Verification Pipeline.”**

It contains:

- the group fixture library and guardrails: `src/patchguard/`, `tests/`,
  `verification/`, `pipeline/`, `check.py`, `AGENTS.md`, `docs/GUARDRAILS.md`;
- the individual executable Layer 2 study: `individual/layer2/`, including the
  AST mutation generator, in-process runner, held-out cases, budget analysis,
  survivor fuzzing, 80 receipt JSON files, raw mutant rows, summary tables and
  figures;
- the scripts used to build the English report and its Chinese reference
  translation (the reports themselves are submitted separately).

## Start here

- `individual/layer2/README.md` — layout, reproduction commands and caveats.
- `individual/layer2/results/summary.json` — every aggregate reported in the
  individual paper.
- `individual/layer2/results/raw.json` — one row per mutant.
- `individual/layer2/DEVELOPMENT_LOG.md` — the AI-assisted work and the errors
  that were found and corrected.

## Reproduce

From the repository root:

```bash
python -m pytest                         # 48 passed
python individual/layer2/collect.py      # writes results/raw.json (~3 s)
python individual/layer2/analyze.py      # summary, tables, figures, receipts
python individual/layer2/validate_model.py
python individual/layer2/fuzz_survivors.py
python individual/layer2/build_report.py # English report; Word optional for PDF
```

Environment: Python 3.14.5, pytest 9.2.0, matplotlib 3.11.2, NumPy 2.5.4.
The experiment is deterministic (fixed mutation order, seed 20261205); only
wall-clock timings vary.

## Scope

The study measures the Layer 2 instrument on one small fixture repository with
synthetic high-risk test edits. It is not a claim about a real agent’s
false-pass rate. The group’s `src/`, `tests/` and `verification/` files are
included unchanged for context.
