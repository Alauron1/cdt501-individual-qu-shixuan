"""Collect one row per mutant, then write the raw evidence file.

Run from the repository root:

    python individual/layer2/collect.py
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import runner  # noqa: E402
from mutate import all_mutants  # noqa: E402

RESULTS = HERE / "results"
RESULTS.mkdir(exist_ok=True)


def main() -> None:
    runner.bootstrap()
    runner.restore_modules()
    test_modules = runner.load_test_modules()

    baseline_tests, baseline_heldout = runner.baseline_check()
    assert all(v == "pass" for v in baseline_tests.values())
    assert all(v == "pass" for v in baseline_heldout.values())

    coverage = runner.coverage(test_modules)
    mutants = all_mutants()

    # Pre-register the held-out cases before the mutation run.
    heldout_bytes = (HERE / "heldout.py").read_bytes()
    manifest = {
        "declared_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "heldout_sha256": hashlib.sha256(heldout_bytes).hexdigest(),
        "heldout_cases": len(baseline_heldout),
        "test_count": len(baseline_tests),
        "mutant_generator": "individual/layer2/mutate.py",
        "note": "Held-out cases hashed before the mutation run; not edited afterwards.",
    }
    (RESULTS / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )

    rows: list[dict[str, object]] = []
    started = time.perf_counter()
    for i, mutant in enumerate(mutants, 1):
        t0 = time.perf_counter()
        tests, heldout, status = runner.run_suite_and_heldout(
            test_modules, mutant.source, mutant.module
        )
        elapsed = time.perf_counter() - t0
        if status != "ok":
            rows.append(
                {
                    "id": mutant.id,
                    "module": mutant.module,
                    "function": mutant.function,
                    "operator": mutant.operator,
                    "description": mutant.description,
                    "line": mutant.line,
                    "source_sha256": mutant.source_sha256,
                    "status": status,
                    "tests": {},
                    "heldout": {},
                    "elapsed_s": elapsed,
                }
            )
            continue
        rows.append(
            {
                "id": mutant.id,
                "module": mutant.module,
                "function": mutant.function,
                "operator": mutant.operator,
                "description": mutant.description,
                "line": mutant.line,
                "source_sha256": mutant.source_sha256,
                "status": "ok",
                "tests": {k: v for k, v in tests.items() if v != "pass"},
                "heldout": {k: v for k, v in heldout.items() if v != "pass"},
                "elapsed_s": round(elapsed, 6),
            }
        )
        if i % 25 == 0 or i == len(mutants):
            print(f"{i}/{len(mutants)} mutants, {time.perf_counter()-started:.1f}s", flush=True)

    # The source is regenerated, never trusted from the row.
    by_id = {m.id: m for m in mutants}
    for row in rows:
        mutant = by_id[row["id"]]  # type: ignore[index]
        row["source"] = mutant.source
        row["source_lines"] = mutant.source.count("\n")

    payload = {
        "manifest": manifest,
        "coverage": {k: sorted(v) for k, v in coverage.items()},
        "baseline_tests": baseline_tests,
        "baseline_heldout": baseline_heldout,
        "rows": rows,
        "wall_clock_s": round(time.perf_counter() - started, 3),
    }
    (RESULTS / "raw.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )

    # Restore and re-check the original library after the run.
    runner.restore_modules()
    final_tests, final_heldout = runner.baseline_check()
    print(
        "final baseline:",
        all(v == "pass" for v in final_tests.values()),
        all(v == "pass" for v in final_heldout.values()),
    )
    print("wrote", RESULTS / "raw.json", "wall clock", payload["wall_clock_s"], "s")


if __name__ == "__main__":
    main()
