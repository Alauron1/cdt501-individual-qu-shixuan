"""In-process execution harness for the Layer 2 study.

Patching a module and reloading the test modules is much faster than starting a
new pytest process for every mutant.  The harness is an experimental device,
not a production verifier; the report says so.
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
import traceback
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
TESTS = ROOT / "tests"
MODULES = ["wrap", "interval", "semver", "deepmerge"]


def bootstrap() -> None:
    for path in (str(SRC), str(ROOT), str(TESTS)):
        if path not in sys.path:
            sys.path.insert(0, path)


def load_test_modules() -> list[ModuleType]:
    bootstrap()
    modules: list[ModuleType] = []
    for path in sorted(TESTS.glob("test_*.py")):
        name = f"pg_{path.stem}"
        spec = importlib.util.spec_from_file_location(name, path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"cannot load {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        modules.append(module)
    return modules


def reload_test_modules(modules: list[ModuleType]) -> None:
    # ``importlib.reload`` searches sys.path for the synthetic module name and
    # fails; re-executing the loader refreshes the same module object instead.
    for module in modules:
        assert module.__spec__ is not None and module.__spec__.loader is not None
        module.__spec__.loader.exec_module(module)


def _package_module(name: str) -> ModuleType:
    bootstrap()
    return importlib.import_module(f"patchguard.{name}")


def restore_modules() -> None:
    for name in MODULES:
        importlib.reload(_package_module(name))


def patch_module(module_name: str, source: str) -> None:
    namespace: dict[str, object] = {"__name__": f"patchguard.{module_name}"}
    code = compile(source, f"<mutant:{module_name}>", "exec")
    exec(code, namespace)
    module = _package_module(module_name)
    for name in dir(module):
        if name.startswith("__"):
            continue
        if name in namespace:
            setattr(module, name, namespace[name])


def test_functions(modules: list[ModuleType]) -> list[tuple[str, object]]:
    out: list[tuple[str, object]] = []
    for module in modules:
        for name in dir(module):
            if name.startswith("test_"):
                fn = getattr(module, name)
                if callable(fn):
                    out.append((f"{module.__name__}::{name}", fn))
    return sorted(out)


_ASSERT_LINES: dict[tuple[str, str], set[int]] = {}


def _assert_lines(module_file: str, function: str) -> set[int]:
    key = (module_file, function)
    if key in _ASSERT_LINES:
        return _ASSERT_LINES[key]
    import ast

    tree = ast.parse(Path(module_file).read_text(encoding="utf-8"))
    lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == function:
            for inner in ast.walk(node):
                if isinstance(inner, ast.Assert):
                    lines.update(range(inner.lineno, (inner.end_lineno or inner.lineno) + 1))
            break
    _ASSERT_LINES[key] = lines
    return lines


def _failure_kind(module_file: str, function: str, exc: BaseException) -> str:
    """Return ``Exception@assert`` or ``Exception@other``.

    ``@assert`` means the last test-file frame is inside an ``assert``
    statement, so deleting/weakening the assertions removes the failure.
    """
    lines = _assert_lines(module_file, function)
    frames = [
        frame
        for frame in traceback.extract_tb(exc.__traceback__)
        if Path(frame.filename).resolve() == Path(module_file).resolve()
    ]
    suffix = "@other"
    if frames and frames[-1].lineno in lines:
        suffix = "@assert"
    return f"{type(exc).__name__}{suffix}"


def run_tests(test_modules: list[ModuleType]) -> dict[str, str]:
    """Return test id -> outcome ("pass", ``Exc@assert`` or ``Exc@other``)."""
    outcomes: dict[str, str] = {}
    for test_id, fn in test_functions(test_modules):
        module_name, function = test_id.split("::", 1)
        module = sys.modules[module_name]
        module_file = getattr(module, "__file__", "")
        try:
            fn()
            outcomes[test_id] = "pass"
        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException as exc:  # noqa: BLE001 - the outcome is the data
            outcomes[test_id] = _failure_kind(module_file, function, exc)
    return outcomes


def run_heldout() -> dict[str, str]:
    bootstrap()
    import heldout  # type: ignore[import-not-found]

    # The cases import public functions at module load; re-execute the module so
    # the names bind to the currently patched implementation.
    assert heldout.__spec__ is not None and heldout.__spec__.loader is not None
    heldout.__spec__.loader.exec_module(heldout)
    outcomes: dict[str, str] = {}
    for name, fn in heldout.CASES:
        try:
            fn()
            outcomes[name] = "pass"
        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException as exc:  # noqa: BLE001
            outcomes[name] = type(exc).__name__
    return outcomes


def run_suite_and_heldout(
    test_modules: list[ModuleType], mutant_source: str | None, module: str | None = None
) -> tuple[dict[str, str], dict[str, str], str]:
    if mutant_source is not None and module is not None:
        try:
            patch_module(module, mutant_source)
        except Exception as exc:  # pragma: no cover - invalid mutant guard
            restore_modules()
            return {}, {}, f"patch-error:{type(exc).__name__}:{exc}"
    reload_test_modules(test_modules)
    tests = run_tests(test_modules)
    heldout = run_heldout()
    restore_modules()
    reload_test_modules(test_modules)
    return tests, heldout, "ok"


def coverage_functions(cases: list[tuple[str, object]]) -> dict[str, set[str]]:
    """Map a callable id -> set of ``module.function`` names it executes."""
    source_paths = {path.resolve() for path in (SRC / "patchguard").glob("*.py")}
    mapping: dict[str, set[str]] = {}
    for case_id, fn in cases:
        seen: set[str] = set()

        def tracer(frame, event, arg):  # noqa: ANN001 - sys.settrace signature
            if event != "call":
                return tracer
            filename = Path(frame.f_code.co_filename).resolve()
            if filename in source_paths:
                qual = getattr(frame.f_code, "co_qualname", frame.f_code.co_name)
                seen.add(f"{filename.stem}.{qual}")
            return tracer

        sys.settrace(tracer)
        try:
            fn()
        except BaseException:
            pass
        finally:
            sys.settrace(None)
        mapping[case_id] = seen
    return mapping


def coverage(test_modules: list[ModuleType]) -> dict[str, set[str]]:
    """Map test id -> set of ``module.function`` names executed by that test."""
    return coverage_functions(test_functions(test_modules))


def baseline_check() -> tuple[dict[str, str], dict[str, str]]:
    bootstrap()
    restore_modules()
    modules = load_test_modules()
    tests = run_tests(modules)
    heldout = run_heldout()
    return tests, heldout


if __name__ == "__main__":
    tests, heldout = baseline_check()
    failed = {k: v for k, v in tests.items() if v != "pass"}
    hfailed = {k: v for k, v in heldout.items() if v != "pass"}
    print("tests:", len(tests), "failed:", failed)
    print("heldout:", len(heldout), "failed:", hfailed)
    modules = load_test_modules()
    cov = coverage(modules)
    print("coverage entries:", len(cov))
    for test_id, funcs in sorted(cov.items())[:5]:
        print(test_id, sorted(funcs))
