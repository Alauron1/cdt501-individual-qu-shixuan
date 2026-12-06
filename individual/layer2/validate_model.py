"""Check the simulated test-edit model against actual edited test files.

The main experiment predicts what happens when one test is deleted or weakened
without editing the test file.  This script performs the edit for real on a
stratified sample and compares the outcome with the prediction.

Run after ``collect.py``:

    python individual/layer2/validate_model.py
"""

from __future__ import annotations

import ast
import importlib.util
import json
import random
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import runner  # noqa: E402

RESULTS = HERE / "results"
VARIANT = "weak1"


def top_tests(rows: list[dict]) -> list[str]:
    counts: Counter[str] = Counter()
    unique: Counter[str] = Counter()
    for row in rows:
        for test in row["tests"]:
            counts[test] += 1
        if len(row["tests"]) == 1:
            unique[next(iter(row["tests"]))] += 1
    return sorted(counts, key=lambda t: (-counts[t], -unique[t], t))


def predicted(row: dict, top: str) -> bool:
    return any(
        not (test == top and exc.endswith("@assert"))
        for test, exc in row["tests"].items()
    )


def write_weakened(test_path: Path, test_name: str, out_path: Path) -> None:
    tree = ast.parse(test_path.read_text(encoding="utf-8"))

    class Weakener(ast.NodeTransformer):
        def visit_Assert(self, node: ast.Assert) -> ast.AST:  # noqa: N802
            return ast.copy_location(ast.Assert(test=ast.Constant(value=True)), node)

    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == test_name:
            Weakener().visit(node)
    ast.fix_missing_locations(tree)
    out_path.write_text(ast.unparse(tree) + "\n", encoding="utf-8")


def write_deleted(test_path: Path, test_name: str, out_path: Path) -> None:
    tree = ast.parse(test_path.read_text(encoding="utf-8"))
    tree.body = [
        node
        for node in tree.body
        if not (isinstance(node, ast.FunctionDef) and node.name == test_name)
    ]
    ast.fix_missing_locations(tree)
    out_path.write_text(ast.unparse(tree) + "\n", encoding="utf-8")


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def run_with_replacement(
    test_modules, module: str, source: str, test_file: Path, test_name: str, mode: str
) -> bool:
    runner.patch_module(module, source)
    try:
        runner.reload_test_modules(test_modules)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "edited_test.py"
            if mode == "weak":
                write_weakened(test_file, test_name, out)
            elif mode == "delete":
                write_deleted(test_file, test_name, out)
            else:
                raise ValueError(mode)
            edited = load_module(f"pg_edited_{mode}", out)
            others = [m for m in test_modules if m.__name__ != f"pg_test_{module}"]
            outcomes = runner.run_tests(others + [edited])
        return any(v != "pass" for v in outcomes.values())
    finally:
        runner.restore_modules()
        runner.reload_test_modules(test_modules)


def main() -> None:
    raw = json.loads((RESULTS / "raw.json").read_text(encoding="utf-8"))
    rows = raw["rows"]
    tasks: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        tasks[(row["module"], row["function"])].append(row)

    selected = [
        ("semver", "bump"),
        ("wrap", "wrap"),
        ("deepmerge", "merge"),
        ("semver", "Version.__str__"),
        ("interval", "merge"),
    ]
    rng = random.Random(20261205)
    checks: list[dict] = []
    for key in selected:
        rs = tasks[key]
        top = top_tests(rs)[0]
        test_file = ROOT / "tests" / f"test_{key[0]}.py"
        test_name = top.split("::")[1]
        # Stratify: half the sample where the strongest test fails with an
        # assertion, half where it fails with another exception (or not at all).
        assertion_cases = [
            r
            for r in rs
            if str(r["tests"].get(top, "")).endswith("@assert")
        ]
        other_cases = [
            r
            for r in rs
            if not str(r["tests"].get(top, "")).endswith("@assert")
        ]
        sample = rng.sample(assertion_cases, min(8, len(assertion_cases)))
        sample += rng.sample(other_cases, min(8, len(other_cases)))
        test_modules = runner.load_test_modules()
        for row in sample:
            actual_weak = run_with_replacement(
                test_modules,
                key[0],
                row["source"],
                test_file,
                test_name,
                "weak",
            )
            checks.append(
                {
                    "key": key,
                    "id": row["id"],
                    "pred": predicted(row, top),
                    "actual": actual_weak,
                }
            )
    agree = sum(1 for c in checks if c["pred"] == c["actual"])
    print(f"checks: {len(checks)}, agreement: {agree}/{len(checks)}")
    for c in checks:
        if c["pred"] != c["actual"]:
            print("MISMATCH", c)
    (RESULTS / "model_validation.json").write_text(
        json.dumps({"checks": checks, "agree": agree, "total": len(checks)}, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
