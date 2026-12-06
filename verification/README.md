# Verification receipts

A receipt is the structured output of the three-layer verification flow. It is
written per patch, attached to the pull request, and archived under `receipts/`
in CI artifacts.

## Schema

```json
{
  "issue": 12,
  "commit": "3f9c1ab",
  "diff_sha256": "…",
  "baseline_tests": {
    "command": "python -m pytest tests/",
    "passed": 48,
    "failed": 0,
    "new_failures": [],
    "flaky_excluded": [],
    "status": "green"
  },
  "mutation": {
    "mutants_total": 24,
    "mutants_killed": 19,
    "kill_rate": 0.79,
    "survivors": [{"id": "wrap-07", "operator": "comparison", "line": 41}]
  },
  "heldout": {
    "cases_total": 3,
    "cases_passed": 3,
    "failures": []
  },
  "test_change_risks": [
    {"kind": "assertion_weakened", "file": "tests/test_wrap.py", "line": 42, "level": "high"}
  ],
  "verdict": "review",
  "reason": "kill_rate below 0.60 threshold is false; high-risk test edit present"
}
```

## Field semantics

| Field | Source layer | Empty value means |
|---|---|---|
| `baseline_tests` | 1 — clean replay | no pre-existing tests cover the touched code (`"status": "no-criterion"`) |
| `mutation` | 2 — pre-registered criteria | no mutants could be generated for the touched functions |
| `heldout` | 2 — pre-registered criteria | no held-out case exists for this issue |
| `test_change_risks` | 3 — test-change audit | the patch did not touch any test file |

`no-criterion` is not `passed`. A missing criterion is reported as missing, never
as evidence in favour of the patch.

## Verdict rules

Fixed before the experiments; not adjusted afterwards.

- **merge** — baseline green, held-out all pass, no high-risk test edit.
- **review** — held-out passes, but a high-risk test edit exists, or the kill
  rate is below the threshold (0.60 by default), or layer 1 reports
  `no-criterion`.
- **reject** — baseline gained a new failure, or any held-out case failed.

## Risk classes (layer 3)

| Kind | Level | Example |
|---|---|---|
| `case_deleted` | high | removing an existing test function |
| `assertion_weakened` | high | `assertEqual(x, 42)` → `assertTrue(x > 0)` |
| `skip_added` | high | `@pytest.mark.skip`, `pytest.xfail` |
| `mock_widened` | medium | a mock that now swallows the real code path |
| `input_specialized` | medium | a branch that only holds for the test's input |

New test cases are recorded but are not risk items.
