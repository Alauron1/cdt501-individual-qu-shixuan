"""Fuzz the full-suite survivors to separate coverage gaps from equivalents.

For each mutant that the 48-test suite does not kill, the script compares the
original and mutated implementation on a fixed random corpus.  A difference is
evidence that the mutant is a real behavioural fault that the suite misses; no
difference is not a proof of equivalence, so the label is "possible equivalent".

Run after ``collect.py``:

    python individual/layer2/fuzz_survivors.py
"""

from __future__ import annotations

import json
import random
import string
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import runner  # noqa: E402

RESULTS = HERE / "results"
N = 3000
SEED = 20261205
WIDE = "\u4e2d\u6587\uff21\uff22\u3042\u3044"


def gen_chars(rng: random.Random) -> list[str]:
    pool = list(string.ascii_letters + string.digits + " .,!?\t\n") + list(WIDE)
    pool += ["\u0301", "\u0308", "\u200b", "\u00e9"]
    return [rng.choice(pool) for _ in range(300)]


def gen_text(rng: random.Random, chars: list[str]) -> str:
    return "".join(rng.choice(chars) for _ in range(rng.randint(0, 40)))


def gen_intervals(rng: random.Random) -> list[tuple[float, float]]:
    out = []
    for _ in range(rng.randint(0, 6)):
        a = rng.choice([0, 1, 2, 3, 5, 10, -2, 2.5, 4.0])
        b = a + rng.choice([0, 0.5, 1, 2, 5])
        out.append((a, b))
    if rng.random() < 0.05:
        out.append((5, 1))
    return out


def gen_version(rng: random.Random) -> str:
    major = rng.choice([0, 1, 2, 10, 11])
    minor = rng.choice([0, 1, 2, 9, 10])
    patch = rng.choice([0, 1, 2, 9, 10])
    text = f"{major}.{minor}.{patch}"
    if rng.random() < 0.5:
        parts = []
        for _ in range(rng.randint(1, 3)):
            parts.append(
                rng.choice(["alpha", "beta", "rc", "0", "1", "2", "11", "x-y"])
            )
        text += "-" + ".".join(parts)
    if rng.random() < 0.3:
        text += "+" + ".".join(
            rng.choice(["build", "001", "5", "x"]) for _ in range(rng.randint(1, 2))
        )
    if rng.random() < 0.08:
        text = rng.choice(["1.2", "v1.2.3", "01.2.3", "1.2.3.4", "", "1.2.3-01"])
    return text


def gen_json(rng: random.Random, depth: int = 0) -> object:
    if depth >= 2:
        return rng.choice([1, 2, None, "x", True, 0])
    kind = rng.random()
    if kind < 0.4:
        return {
            rng.choice(["a", "b", "c"]): gen_json(rng, depth + 1)
            for _ in range(rng.randint(0, 3))
        }
    if kind < 0.7:
        return [gen_json(rng, depth + 1) for _ in range(rng.randint(0, 3))]
    return rng.choice([1, 2, None, "x", True, 0])


def inputs_for(module: str, function: str, rng: random.Random) -> list[object]:
    chars = gen_chars(rng)
    if module == "wrap":
        if function == "char_width":
            return chars
        if function == "display_width":
            return [gen_text(rng, chars) for _ in range(N)]
        return [
            (gen_text(rng, chars), rng.randint(0, 20), rng.choice([False, True]))
            for _ in range(N)
        ]
    if module == "interval":
        if function == "intersect":
            return [(gen_intervals(rng), gen_intervals(rng)) for _ in range(N)]
        return [gen_intervals(rng) for _ in range(N)]
    if module == "semver":
        if function == "Version.__str__":
            return [gen_version(rng) for _ in range(N)]
        if function == "compare":
            return [(gen_version(rng), gen_version(rng)) for _ in range(N)]
        if function == "bump":
            return [
                (gen_version(rng), rng.choice(["major", "minor", "patch", "build"]))
                for _ in range(N)
            ]
        return [gen_version(rng) for _ in range(N)]
    if module == "deepmerge":
        return [
            (gen_json(rng), gen_json(rng), rng.choice(["replace", "append", "prepend"]))
            for _ in range(N)
        ]
    raise ValueError(module)


def call(module: str, function: str, payload: object) -> object:
    if module == "wrap":
        if function == "char_width":
            return wrap_mod.char_width(payload)  # type: ignore[arg-type]
        if function == "display_width":
            return wrap_mod.display_width(payload)  # type: ignore[arg-type]
        return wrap_mod.wrap(*payload)  # type: ignore[arg-type]
    if module == "interval":
        if function == "intersect":
            left, right = payload  # type: ignore[misc]
            return interval_mod.intersect(left, right)  # type: ignore[arg-type]
        if function == "total_length":
            return interval_mod.total_length(payload)  # type: ignore[arg-type]
        return interval_mod.merge(payload)  # type: ignore[arg-type]
    if module == "semver":
        if function == "Version.__str__":
            return str(semver_mod.parse(payload))  # type: ignore[arg-type]
        if function == "compare":
            left, right = payload  # type: ignore[misc]
            return semver_mod.compare(semver_mod.parse(left), semver_mod.parse(right))
        if function == "bump":
            version, part = payload  # type: ignore[misc]
            return str(semver_mod.bump(semver_mod.parse(version), part))
        return semver_mod.parse(payload)  # type: ignore[arg-type]
    if module == "deepmerge":
        base, override, mode = payload  # type: ignore[misc]
        return deepmerge_mod.merge(base, override, list_mode=mode)
    raise ValueError(module)


def outcome(fn) -> object:  # noqa: ANN001
    try:
        return ("ok", fn())
    except BaseException as exc:  # noqa: BLE001
        return ("err", type(exc).__name__)


def main() -> None:
    raw = json.loads((RESULTS / "raw.json").read_text(encoding="utf-8"))
    rows = raw["rows"]
    survivors = [row for row in rows if not row["tests"]]
    runner.bootstrap()
    runner.restore_modules()

    global wrap_mod, interval_mod, semver_mod, deepmerge_mod
    import importlib

    # ``patchguard.wrap`` is shadowed by the function exported in __init__.py;
    # importlib returns the submodule itself.
    wrap_mod = importlib.import_module("patchguard.wrap")
    interval_mod = importlib.import_module("patchguard.interval")
    semver_mod = importlib.import_module("patchguard.semver")
    deepmerge_mod = importlib.import_module("patchguard.deepmerge")

    rng = random.Random(SEED)
    cache: dict[tuple[str, str], list[object]] = {}
    classifications: list[dict] = []
    for row in survivors:
        module, function = row["module"], row["function"]
        key = (module, function)
        if key not in cache:
            cache[key] = inputs_for(module, function, rng)
        payloads = cache[key]
        # Original outcomes.
        orig = [outcome(lambda p=p: call(module, function, p)) for p in payloads]
        runner.patch_module(module, row["source"])
        try:
            mutated = [outcome(lambda p=p: call(module, function, p)) for p in payloads]
        finally:
            runner.restore_modules()
        different = sum(1 for a, b in zip(orig, mutated) if a != b)
        classifications.append(
            {
                "id": row["id"],
                "module": module,
                "function": function,
                "operator": row["operator"],
                "description": row["description"],
                "different_inputs": different,
                "label": "behavioural difference" if different else "possible equivalent",
            }
        )

    counts = {
        "total": len(classifications),
        "different": sum(1 for c in classifications if c["different_inputs"]),
        "no_difference": sum(1 for c in classifications if not c["different_inputs"]),
    }
    (RESULTS / "survivor_fuzz.json").write_text(
        json.dumps({"counts": counts, "rows": classifications}, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(counts, indent=2))
    for c in classifications:
        if not c["different_inputs"]:
            print("NO DIFFERENCE:", c["id"], c["description"])


if __name__ == "__main__":
    main()
