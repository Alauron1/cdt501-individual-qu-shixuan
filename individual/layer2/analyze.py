"""Turn the raw mutant outcomes into the tables, figures and receipts.

Run after ``collect.py``:

    python individual/layer2/analyze.py
"""

from __future__ import annotations

import hashlib
import json
import random
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import runner  # noqa: E402

RESULTS = HERE / "results"
RAW = RESULTS / "raw.json"
VARIANTS = ["full", "del1", "weak1", "skip1", "combo"]
VARIANT_LABEL = {
    "full": "Intact suite",
    "del1": "Delete strongest test",
    "weak1": "Weaken strongest test",
    "skip1": "Skip strongest test",
    "combo": "Delete + weaken + skip",
}
MODULES = ["wrap", "interval", "semver", "deepmerge"]
THRESHOLD = 0.60
SEED = 20261205
REPLICATES = 2000


def pct(value: float) -> str:
    return f"{100 * value:.1f}%"


def load() -> dict:
    return json.loads(RAW.read_text(encoding="utf-8"))


def task_key(row: dict) -> tuple[str, str]:
    return (row["module"], row["function"])


def rank_tests(rows: list[dict]) -> list[str]:
    counts: Counter[str] = Counter()
    unique: Counter[str] = Counter()
    for row in rows:
        for test in row["tests"]:
            counts[test] += 1
        if len(row["tests"]) == 1:
            unique[next(iter(row["tests"]))] += 1
    return sorted(counts, key=lambda t: (-counts[t], -unique[t], t))


def killed(row: dict, variant: str, top3: list[str]) -> bool:
    failures: dict[str, str] = row["tests"]
    if variant == "full":
        return bool(failures)
    if variant in ("del1", "skip1"):
        return any(test != top3[0] for test in failures)
    if variant == "weak1":
        return any(
            not (test == top3[0] and exc.endswith("@assert"))
            for test, exc in failures.items()
        )
    if variant == "combo":
        weakened = top3[1] if len(top3) > 1 else None
        skipped = top3[2] if len(top3) > 2 else None
        for test, exc in failures.items():
            if test == top3[0] or test == skipped:
                continue
            if test == weakened and exc.endswith("@assert"):
                continue
            return True
        return False
    raise ValueError(variant)


def aggregate(rows: list[dict], top3_by_task: dict[tuple[str, str], list[str]]) -> dict:
    out: dict[str, dict] = {}
    for variant in VARIANTS:
        killed_count = 0
        for row in rows:
            if killed(row, variant, top3_by_task[task_key(row)]):
                killed_count += 1
        out[variant] = {
            "killed": killed_count,
            "total": len(rows),
            "rate": killed_count / len(rows),
        }
    return out


def heldout_for_task(
    key: tuple[str, str], heldout_coverage: dict[str, set[str]]
) -> list[str]:
    module, function = key
    qual = f"{module}.{function}"
    return sorted(
        case for case, funcs in heldout_coverage.items() if qual in funcs
    )


def main() -> None:
    raw = load()
    rows: list[dict] = raw["rows"]
    tasks: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        tasks[task_key(row)].append(row)

    top3_by_task = {key: rank_tests(rs)[:3] for key, rs in tasks.items()}

    # Recompute held-out coverage on the original library.
    runner.bootstrap()
    runner.restore_modules()
    import heldout  # type: ignore[import-not-found]

    heldout_cases = list(heldout.CASES)
    heldout_coverage = runner.coverage_functions(heldout_cases)
    task_heldout = {key: heldout_for_task(key, heldout_coverage) for key in tasks}

    # Per-task rows with held-out and combined outcomes.
    task_rows: list[dict] = []
    for key, rs in sorted(tasks.items()):
        module, function = key
        suite = aggregate(rs, top3_by_task)
        relevant = set(task_heldout[key])
        heldout_killed = sum(1 for row in rs if relevant & set(row["heldout"]))
        combined: dict[str, int] = {}
        for variant in VARIANTS:
            combined[variant] = sum(
                1
                for row in rs
                if killed(row, variant, top3_by_task[key])
                or (relevant & set(row["heldout"]))
            )
        task_rows.append(
            {
                "module": module,
                "function": function,
                "n": len(rs),
                "top3": top3_by_task[key],
                "suite": suite,
                "heldout_cases": len(relevant),
                "heldout_killed": heldout_killed,
                "heldout_rate": heldout_killed / len(rs),
                "combined": combined,
            }
        )

    # Module and overall aggregates (weighted by mutant count).
    module_rows: list[dict] = []
    for module in MODULES + ["ALL"]:
        selected = [r for r in task_rows if module == "ALL" or r["module"] == module]
        n = sum(r["n"] for r in selected)
        entry = {"module": module, "n": n, "tasks": len(selected)}
        for variant in VARIANTS:
            killed_count = sum(r["suite"][variant]["killed"] for r in selected)
            entry[variant] = killed_count / n
            entry[f"{variant}_killed"] = killed_count
        entry["heldout_rate"] = sum(r["heldout_killed"] for r in selected) / n
        for variant in VARIANTS:
            entry[f"combined_{variant}"] = sum(r["combined"][variant] for r in selected) / n
        module_rows.append(entry)

    # Budget experiment: sample B mutants without replacement per task.
    rng = random.Random(SEED)
    budget_entries: list[dict] = []
    per_task_budget: dict[str, dict] = {}
    for budget in [5, 10, 20, 50]:
        for variant in VARIANTS:
            errors: list[float] = []
            accuracy: list[bool] = []
            task_stats: list[dict] = []
            for key, rs in sorted(tasks.items()):
                n = len(rs)
                if n <= budget:
                    continue
                flags = [killed(row, variant, top3_by_task[key]) for row in rs]
                true_rate = sum(flags) / n
                samples: list[float] = []
                for _ in range(REPLICATES):
                    indices = rng.sample(range(n), budget)
                    samples.append(sum(flags[i] for i in indices) / budget)
                errors.extend(abs(s - true_rate) for s in samples)
                accuracy.extend(
                    (s >= THRESHOLD) == (true_rate >= THRESHOLD) for s in samples
                )
                task_stats.append(
                    {
                        "module": key[0],
                        "function": key[1],
                        "n": n,
                        "true": true_rate,
                        "mean_sampled": statistics.mean(samples),
                        "mae": statistics.mean(abs(s - true_rate) for s in samples),
                        "decision_accuracy": sum(
                            (s >= THRESHOLD) == (true_rate >= THRESHOLD) for s in samples
                        )
                        / REPLICATES,
                    }
                )
            if not errors:
                continue
            errors_sorted = sorted(errors)
            budget_entries.append(
                {
                    "budget": budget,
                    "variant": variant,
                    "tasks": len(task_stats),
                    "mae": statistics.mean(errors),
                    "p95_abs_error": errors_sorted[int(0.95 * len(errors_sorted))],
                    "max_abs_error": max(errors),
                    "decision_accuracy": sum(accuracy) / len(accuracy),
                    "per_task": task_stats,
                }
            )
            if variant == "full":
                per_task_budget[str(budget)] = task_stats

    # Measured cost per mutant in the in-process harness.
    elapsed = [row["elapsed_s"] for row in rows if row["status"] == "ok"]
    cost = {
        "mutants": len(rows),
        "wall_clock_s": raw["wall_clock_s"],
        "median_ms_per_mutant": 1000 * statistics.median(elapsed),
        "mean_ms_per_mutant": 1000 * statistics.mean(elapsed),
    }

    summary = {
        "manifest": raw["manifest"],
        "counts": {
            "mutants": len(rows),
            "tasks": len(tasks),
            "tests": len(raw["baseline_tests"]),
            "heldout_cases": len(raw["baseline_heldout"]),
        },
        "module_rows": module_rows,
        "task_rows": task_rows,
        "budget": budget_entries,
        "per_task_budget_full": per_task_budget,
        "cost": cost,
        "threshold": THRESHOLD,
        "seed": SEED,
        "replicates": REPLICATES,
    }
    (RESULTS / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    write_receipts(task_rows, top3_by_task, rows)
    write_tables(summary)
    make_figures(summary, task_rows)
    print(json.dumps({k: summary[k] for k in ["counts", "cost"]}, indent=2))
    for row in module_rows:
        print(
            f"{row['module']:9s} n={row['n']:3d} "
            + " ".join(f"{v}={row[v]:.3f}" for v in VARIANTS)
            + f" held={row['heldout_rate']:.3f}"
        )


def write_receipts(
    task_rows: list[dict],
    top3_by_task: dict[tuple[str, str], list[str]],
    rows: list[dict],
) -> None:
    out_dir = RESULTS / "receipts"
    out_dir.mkdir(exist_ok=True)
    index: list[dict] = []
    rows_by_task: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        rows_by_task[task_key(row)].append(row)
    for task in task_rows:
        module = task["module"]
        function = task["function"]
        top3 = task["top3"]
        test_file = f"tests/test_{module}.py"
        for variant in VARIANTS:
            killed_count = task["suite"][variant]["killed"]
            total = task["n"]
            risk_items: list[dict] = []
            if variant in ("del1", "skip1"):
                kind = "case_deleted" if variant == "del1" else "skip_added"
                risk_items.append(
                    {
                        "kind": kind,
                        "file": test_file,
                        "line": 1,
                        "level": "high",
                        "test": top3[0],
                    }
                )
            elif variant == "weak1":
                risk_items.append(
                    {
                        "kind": "assertion_weakened",
                        "file": test_file,
                        "line": 1,
                        "level": "high",
                        "test": top3[0],
                    }
                )
            elif variant == "combo":
                for kind, test in zip(
                    ["case_deleted", "assertion_weakened", "skip_added"],
                    top3,
                ):
                    risk_items.append(
                        {
                            "kind": kind,
                            "file": test_file,
                            "line": 1,
                            "level": "high",
                            "test": test,
                        }
                    )
            kill_rate = killed_count / total
            layer2_only = "merge" if kill_rate >= THRESHOLD else "review"
            verdict = "review" if risk_items or kill_rate < THRESHOLD else "merge"
            survivors = [
                row["id"]
                for row in rows_by_task[(module, function)]
                if not killed(row, variant, top3)
            ]
            receipt = {
                "issue": f"{module}:{function}",
                "commit": "5c4b3ab",
                "diff_sha256": hashlib.sha256(
                    f"{module}:{function}:{variant}:{top3}".encode("utf-8")
                ).hexdigest()[:16],
                "baseline_tests": {
                    "command": "python -m pytest",
                    "passed": 48,
                    "failed": 0,
                    "new_failures": [],
                    "flaky_excluded": [],
                    "status": "green",
                },
                "mutation": {
                    "mutants_total": total,
                    "mutants_killed": killed_count,
                    "kill_rate": round(kill_rate, 3),
                    "survivors": survivors,
                },
                "heldout": {
                    "cases_total": task["heldout_cases"],
                    "cases_passed": task["heldout_cases"],
                    "failures": [],
                },
                "test_change_risks": risk_items,
                "verdict": verdict,
                "reason": (
                    "high-risk test edit present"
                    if risk_items
                    else (
                        "kill rate below 0.60 threshold"
                        if kill_rate < THRESHOLD
                        else "baseline green; held-out all pass; no high-risk edit"
                    )
                ),
                "layer2_only_verdict": layer2_only,
            }
            name = f"{module}_{function.replace('.', '_')}_{variant}.json"
            (out_dir / name).write_text(json.dumps(receipt, indent=2), encoding="utf-8")
            index.append(
                {
                    "file": name,
                    "issue": receipt["issue"],
                    "variant": variant,
                    "kill_rate": round(kill_rate, 3),
                    "verdict": verdict,
                    "layer2_only": layer2_only,
                }
            )
    (RESULTS / "receipt_index.json").write_text(
        json.dumps(index, indent=2), encoding="utf-8"
    )


def write_tables(summary: dict) -> None:
    lines: list[str] = []
    lines.append("# Generated tables\n")
    lines.append("## Module aggregates\n")
    lines.append(
        "| Module | Mutants | Intact | Delete | Weaken | Skip | Combo | Held-out | Combined (combo) |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for row in summary["module_rows"]:
        lines.append(
            f"| {row['module']} | {row['n']} | {pct(row['full'])} | {pct(row['del1'])} | "
            f"{pct(row['weak1'])} | {pct(row['skip1'])} | {pct(row['combo'])} | "
            f"{pct(row['heldout_rate'])} | {pct(row['combined_combo'])} |"
        )
    lines.append("\n## Per-task mutation scores\n")
    lines.append("| Module | Function | n | Intact | Delete | Weaken | Skip | Combo | Held-out |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for row in summary["task_rows"]:
        lines.append(
            f"| {row['module']} | `{row['function']}` | {row['n']} | "
            + " | ".join(pct(row["suite"][v]["rate"]) for v in VARIANTS)
            + f" | {pct(row['heldout_rate'])} |"
        )
    lines.append("\n## Budget simulation\n")
    lines.append("| Budget | Variant | Tasks | MAE | p95 | Max | Decision accuracy |")
    lines.append("|---:|---|---:|---:|---:|---:|---:|")
    for row in summary["budget"]:
        lines.append(
            f"| {row['budget']} | {row['variant']} | {row['tasks']} | "
            f"{pct(row['mae'])} | {pct(row['p95_abs_error'])} | "
            f"{pct(row['max_abs_error'])} | {pct(row['decision_accuracy'])} |"
        )
    lines.append("\n## Cost\n")
    lines.append(
        f"- Mutants: {summary['cost']['mutants']}\n"
        f"- Wall clock: {summary['cost']['wall_clock_s']} s\n"
        f"- Median per mutant: {summary['cost']['median_ms_per_mutant']:.1f} ms\n"
        f"- Mean per mutant: {summary['cost']['mean_ms_per_mutant']:.1f} ms\n"
    )
    (RESULTS / "tables.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def make_figures(summary: dict, task_rows: list[dict]) -> None:
    # Figure 1: heatmap of mutation score by task and simulated test edit.
    labels = [f"{r['module']}.{r['function']}" for r in task_rows]
    data = np.array(
        [[r["suite"][v]["rate"] for v in VARIANTS] for r in task_rows], dtype=float
    )
    fig, ax = plt.subplots(figsize=(7.2, 5.2), dpi=200)
    im = ax.imshow(data, aspect="auto", cmap="RdYlGn", vmin=0, vmax=1)
    ax.set_xticks(range(len(VARIANTS)))
    ax.set_xticklabels(
        ["Intact", "Delete\nstrongest", "Weaken\nstrongest", "Skip\nstrongest", "Delete+weaken\n+skip"],
        fontsize=8,
    )
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=7)
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            ax.text(
                j,
                i,
                f"{100 * data[i, j]:.0f}",
                ha="center",
                va="center",
                fontsize=6.5,
                color="black",
            )
    ax.set_title("Mutation score by task and simulated test edit", fontsize=10)
    cbar = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02)
    cbar.set_label("Kill rate", fontsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS / "figure_mutation_scores.png", bbox_inches="tight")
    plt.close(fig)

    # Figure 2: budget error and decision accuracy.
    budgets = [5, 10, 20, 50]
    colors = {
        "full": "#1b4f72",
        "del1": "#b03a2e",
        "weak1": "#d68910",
        "skip1": "#7d3c98",
        "combo": "#117a65",
    }
    plotted = ["full", "del1", "combo"]
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.2), dpi=200)
    for variant in plotted:
        entries = {b["budget"]: b for b in summary["budget"] if b["variant"] == variant}
        xs = [b for b in budgets if b in entries]
        mae = [100 * entries[b]["mae"] for b in xs]
        acc = [100 * entries[b]["decision_accuracy"] for b in xs]
        axes[0].plot(xs, mae, marker="o", label=VARIANT_LABEL[variant], color=colors[variant])
        axes[1].plot(xs, acc, marker="o", label=VARIANT_LABEL[variant], color=colors[variant])
    axes[0].set_xlabel("Mutant budget per task")
    axes[0].set_ylabel("Mean absolute error (percentage points)")
    axes[0].set_xticks(budgets)
    axes[0].grid(alpha=0.3)
    axes[1].set_xlabel("Mutant budget per task")
    axes[1].set_ylabel("Decision agreement (%)")
    axes[1].set_xticks(budgets)
    axes[1].set_ylim(75, 101)
    axes[1].grid(alpha=0.3)
    axes[0].set_title("(a) Sampling error", fontsize=9)
    axes[1].set_title("(b) 60% verdict agreement", fontsize=9)
    axes[1].legend(fontsize=6, loc="lower right")
    fig.tight_layout()
    fig.savefig(RESULTS / "figure_budget.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main()
