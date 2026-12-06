# Layer 2: executable held-out cases, mutant budget and credential

This folder is the individual contribution of Qu Shixuan (3229516) to the CDT501
group project. It turns the group's Layer 2 design into a runnable experiment on
the inherited fixture library. The group's `src/`, `tests/` and `verification/`
files are not modified.

## What is measured

- 361 single-point mutants generated inside 16 functions of the four fixture
  modules.
- The intact 48-test suite plus four simulated high-risk test edits: delete,
  weaken or skip the strongest covering test, and a three-edit combination.
- 25 held-out cases, hashed before the mutation run.
- Sampled kill rates at budgets of 5, 10, 20 and 50 mutants per task, with 2,000
  replicates per budget and condition.
- The four-field receipt (baseline, mutation, held-out, test-change risks) for
  every task and condition.

## Files

| File | Purpose |
|---|---|
| `mutate.py` | AST mutation generator; one function body at a time; eight operators |
| `runner.py` | In-process patching, test execution, held-out execution and coverage |
| `heldout.py` | 25 held-out cases written from the module docstrings and public API |
| `collect.py` | Runs the baseline and every mutant; writes `results/raw.json` |
| `analyze.py` | Writes `results/summary.json`, tables, figures and receipts |
| `validate_model.py` | Compares the simulated weakening model with real edited test files |
| `fuzz_survivors.py` | Checks full-suite survivors on a 3,000-input corpus per function |
| `build_report.py` | Builds the English individual report `.docx` from the results |
| `build_report_cn.py` | Builds the Chinese reference translation (not the submitted version) |
| `results/` | Raw data, summary, tables, figures, receipts and validation records |

## Reproduce

From the repository root (`patchguard-demo/`):

```bash
python -m pytest                         # 48 passed
python individual/layer2/collect.py      # ~3 s, writes results/raw.json
python individual/layer2/analyze.py      # writes summary, tables, figures, receipts
python individual/layer2/validate_model.py
python individual/layer2/fuzz_survivors.py
```

The report build additionally needs Word for the PDF export; the `.docx` itself
is produced by `python individual/layer2/build_report.py`. The Chinese
reference translation is produced by `python individual/layer2/build_report_cn.py`;
the English `.docx` is the submitted version.

Environment used: Python 3.14.5, pytest 9.2.0, matplotlib 3.11.2, NumPy 2.5.4.
The experiment itself is deterministic (fixed mutation order, seed 20261205);
only wall-clock timings vary.

## Key records

- `results/raw.json`: one row per mutant, with the source, failing tests,
  failing held-out cases and wall clock.
- `results/summary.json`: module and task aggregates, budget simulation, cost.
- `results/tables.md`: the tables used in the report.
- `results/receipts/`: 80 receipt JSON files (16 tasks x 5 conditions).
- `results/model_validation.json`: 62/62 agreement for the weakening model.
- `results/survivor_fuzz.json`: 31/38 full-suite survivors show a behavioural
  difference on the fixed corpus; 7 are conservatively treated as possible
  equivalents.

## Scope and caveats

- One repository, one language, one test framework and synthetic test edits.
  The study measures the Layer 2 instrument, not a real agent's false-pass rate.
- Mutants are not filtered for equivalence. Kill rates are lower bounds and
  escape rates are upper bounds.
- Held-out cases were written after reading the code, so they are independent of
  the test suite but not blind.
- The in-process harness is an experimental device; a CI implementation would
  use subprocesses and be slower.

## AI assistance

The first drafts of the scripts, the 25 held-out cases, the table/figure code
and the report prose were produced with DeepSeek V4.1 Flash through OpenCode.
They were checked by running the baseline (48/48 tests, 25/25 cases), by
validating the weakening model against real edited test files (62/62), by
fuzzing the surviving mutants (31/38 differences), and by recomputing the
reported percentages from `results/raw.json`. The report's Attribution and AI
assistance section lists the specific errors that were found and corrected.
