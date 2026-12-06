# Development log: AI-assisted work and corrections

This log records the concrete errors found while building the Layer 2 study. It
is supporting evidence for the "Attribution and AI assistance" section of the
report; the raw outputs are under `results/`.

## 2026-12-05: first run

- Generated `mutate.py`, `runner.py`, `heldout.py` and `collect.py` with DeepSeek
  V4.1 Flash through OpenCode.
- Baseline before any mutant: 48/48 pytest cases and 25/25 held-out cases pass.
- First full collection crashed on the first mutant whose test expected a
  `ValueError`:

  ```
  Failed: DID NOT RAISE ValueError
  ```

  Cause: `run_tests` caught only `Exception`, but pytest's `Failed` inherits
  `BaseException`. The failure was not recorded; the process stopped.
  Correction: catch `BaseException`, re-raise `KeyboardInterrupt` and
  `SystemExit`. The full collection then completed and the baseline re-check
  passed.

## 2026-12-05: weakening model

- The first model treated a failure as removable by weakening only when the
  exception was `AssertionError`.
- Check against real edited test files (top test's `assert` statements replaced
  with `assert True`): 70/80 agreement. The ten mismatches were `TypeError` or
  similar raised **inside** an assertion expression; removing the assertion also
  removes the expression, so the failure disappears.
- Correction: classify each failure by the last test-file traceback frame; if
  that line is inside an `assert` statement, the failure is `@assert` and is
  removed by weakening. Re-validation: 62/62 agreement. The check is in
  `validate_model.py` and `results/model_validation.json`.

## 2026-12-05: harness reload

- `importlib.reload` raised:

  ```
  ModuleNotFoundError: spec not found for the module 'pg_test_deepmerge'
  ```

  Cause: the test modules are loaded from file paths under synthetic names that
  are not on `sys.path`.
- Correction: re-execute the module's loader in place (`module.__spec__.loader.exec_module(module)`).
- A related issue: the held-out module imported public functions at load time,
  so after patching a module its cached names still pointed at the original
  implementation. Correction: re-execute `heldout` before each held-out run.

## 2026-12-05: survivor fuzz

- `import patchguard.wrap as wrap_mod` binds the `wrap` function exported by
  `patchguard/__init__.py`, not the submodule. The first fuzz run therefore
  called an attribute on a function, recorded an `AttributeError` for both
  original and mutant, and reported no difference for every `wrap` survivor.
- Correction: `importlib.import_module("patchguard.wrap")`. The count of
  full-suite survivors with an observable difference rose from 18 to 31 of 38
  (`results/survivor_fuzz.json`).

## Final checks

- Untouched baseline: 48/48 tests and 25/25 held-out cases pass, before and
  after every collection run.
- All mutants compile and differ from the original AST; no-op sources are
  removed by `generate_mutants`.
- Weakening model: 62/62 agreement with real edited files.
- Survivors: 31/38 show a behavioural difference on 3,000 inputs per function;
  7 show none on this corpus and are treated as possible equivalents.
- Report tables were regenerated from `results/raw.json` through
  `results/summary.json`; page count is checked after export to PDF.
