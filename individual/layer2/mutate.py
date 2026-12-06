"""Deterministic AST mutation generator for the patchguard fixture library.

The generator is intentionally small and dependency-free.  It produces
single-point mutants inside one function body at a time, which is the
restriction Layer 2 of the group design applies to a touched function.

The module is part of the individual study, not of the group prototype.
"""

from __future__ import annotations

import ast
import copy
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "patchguard"

BIN_OPS = {
    "Add": lambda: ast.Add(),
    "Sub": lambda: ast.Sub(),
    "Mult": lambda: ast.Mult(),
    "Div": lambda: ast.Div(),
    "FloorDiv": lambda: ast.FloorDiv(),
    "Mod": lambda: ast.Mod(),
}
BIN_REPLACEMENTS = {
    "Add": ["Sub", "Mult"],
    "Sub": ["Add"],
    "Mult": ["Div", "Add"],
    "Div": ["Mult", "FloorDiv"],
    "FloorDiv": ["Div"],
    "Mod": ["Mult"],
}
CMP_REPLACEMENTS = {
    "Lt": ["LtE", "Gt"],
    "LtE": ["Lt", "GtE"],
    "Gt": ["GtE", "Lt"],
    "GtE": ["Gt", "LtE"],
    "Eq": ["NotEq"],
    "NotEq": ["Eq"],
}
UNARY_REPLACEMENTS = {"USub": ["UAdd"], "UAdd": ["USub"]}


def _op_name(node: ast.AST) -> str:
    return type(node).__name__


def iter_nodes(node: ast.AST) -> Iterator[ast.AST]:
    """Yield every AST node in a stable pre-order."""
    yield node
    for _field, value in ast.iter_fields(node):
        if isinstance(value, list):
            for item in value:
                if isinstance(item, ast.AST):
                    yield from iter_nodes(item)
        elif isinstance(value, ast.AST):
            yield from iter_nodes(value)


def replace_at(node: ast.AST, target: int, replacement: ast.AST) -> ast.AST:
    """Return *node* with the pre-order node at *target* replaced."""
    counter = [0]

    def rec(current: ast.AST) -> ast.AST:
        if counter[0] == target:
            counter[0] += 1
            return replacement
        counter[0] += 1
        for field, value in list(ast.iter_fields(current)):
            if isinstance(value, list):
                setattr(
                    current,
                    field,
                    [rec(item) if isinstance(item, ast.AST) else item for item in value],
                )
            elif isinstance(value, ast.AST):
                setattr(current, field, rec(value))
        return current

    return rec(node)


def _is_docstring(node: ast.AST, parent: ast.AST | None) -> bool:
    if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
        return False
    if not isinstance(parent, ast.Expr):
        return False
    # A docstring is the first statement of a module, class or function.
    # The parent chain is not tracked here; message strings are filtered below
    # by whitespace and length, so this helper is only a coarse guard.
    return False


def _message_like(value: str) -> bool:
    return len(value) > 30 or " " in value or ":" in value or "{" in value


@dataclass(frozen=True)
class Mutant:
    id: str
    module: str
    function: str
    operator: str
    line: int
    description: str
    source: str
    source_sha256: str


class _Collector:
    def __init__(self) -> None:
        self.candidates: list[tuple[int, str, str, str, ast.AST, int]] = []
        self._function = ""
        self._skip: set[int] = set()
        self._lines: dict[int, int] = {}

    def collect(self, body: list[ast.stmt], function: str) -> None:
        self._function = function
        # A docstring is a no-op; mutating it produces an equivalent mutant.
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
            if isinstance(body[0].value.value, str):
                self._skip.add(id(body[0]))
                self._skip.add(id(body[0].value))
        # Assign an index to every node in pre-order, then keep the targetable
        # nodes.  replace_at() uses the same pre-order.
        index = 0
        for stmt in body:
            for node in iter_nodes(stmt):
                self._lines[index] = getattr(node, "lineno", 0)
                if id(node) not in self._skip:
                    self._inspect(node, index)
                index += 1

    def _add(self, index: int, operator: str, description: str, replacement: ast.AST) -> None:
        self.candidates.append(
            (
                index,
                operator,
                description,
                self._function,
                replacement,
                self._lines.get(index, 0),
            )
        )

    def _inspect(self, node: ast.AST, index: int) -> None:
        if isinstance(node, ast.BinOp):
            old = _op_name(node.op)
            for new in BIN_REPLACEMENTS.get(old, []):
                self._add(
                    index,
                    "AOR",
                    f"{old} -> {new}",
                    ast.BinOp(left=node.left, op=BIN_OPS[new](), right=node.right),
                )
        elif isinstance(node, ast.AugAssign):
            old = _op_name(node.op)
            for new in BIN_REPLACEMENTS.get(old, []):
                self._add(
                    index,
                    "AOR",
                    f"{old}= -> {new}=",
                    ast.AugAssign(target=node.target, op=BIN_OPS[new](), value=node.value),
                )
        elif isinstance(node, ast.BoolOp):
            new = "Or" if isinstance(node.op, ast.And) else "And"
            self._add(
                index,
                "LCR",
                f"{_op_name(node.op)} -> {new}",
                ast.BoolOp(op=ast.Or() if new == "Or" else ast.And(), values=node.values),
            )
        elif isinstance(node, ast.Compare) and len(node.ops) == 1:
            old = _op_name(node.ops[0])
            for new in CMP_REPLACEMENTS.get(old, []):
                op = getattr(ast, new)()
                self._add(
                    index,
                    "ROR",
                    f"{old} -> {new}",
                    ast.Compare(left=node.left, ops=[op], comparators=node.comparators),
                )
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            self._add(index, "UOI", "not x -> x", node.operand)
        elif isinstance(node, ast.UnaryOp) and _op_name(node.op) in UNARY_REPLACEMENTS:
            old = _op_name(node.op)
            new = UNARY_REPLACEMENTS[old][0]
            replacement = ast.UnaryOp(
                op=(ast.USub() if new == "USub" else ast.UAdd()), operand=node.operand
            )
            self._add(index, "UOI", f"{old} -> {new}", replacement)
        elif isinstance(node, ast.Constant):
            self._collect_constant(node, index)
        elif isinstance(node, ast.Return) and node.value is not None:
            self._add(
                index,
                "RVR",
                "return value -> None",
                ast.Return(value=ast.Constant(value=None)),
            )
        elif isinstance(node, ast.If):
            # Predicate negation.
            self._add(
                index,
                "NEG",
                "negate if predicate",
                ast.If(
                    test=ast.UnaryOp(op=ast.Not(), operand=node.test),
                    body=copy.deepcopy(node.body),
                    orelse=copy.deepcopy(node.orelse),
                ),
            )
            # Statement deletion.
            self._add(index, "SDL", "delete if statement", ast.Pass())
        elif isinstance(node, (ast.Assign, ast.AugAssign)) and not isinstance(node, ast.AugAssign):
            self._add(index, "SDL", "delete assignment", ast.Pass())
        elif isinstance(node, (ast.Expr, ast.Raise, ast.Continue, ast.Break)):
            self._add(index, "SDL", f"delete {_op_name(node).lower()}", ast.Pass())

    def _collect_constant(self, node: ast.Constant, index: int) -> None:
        value = node.value
        if isinstance(value, bool):
            self._add(index, "CR", f"{value} -> {not value}", ast.Constant(value=not value))
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            variants = [value + 1, value - 1, 0 if value != 0 else 1]
            seen: set[object] = set()
            for new in variants:
                if new == value or new in seen:
                    continue
                seen.add(new)
                self._add(index, "CR", f"{value!r} -> {new!r}", ast.Constant(value=new))
        elif isinstance(value, str):
            if _message_like(value):
                return
            self._add(index, "CR", f"{value!r} -> ''", ast.Constant(value=""))
            self._add(index, "CR", f"{value!r} -> 'mutant'", ast.Constant(value="mutant"))
        elif value is None:
            self._add(index, "CR", "None -> 0", ast.Constant(value=0))


def _find_functions(tree: ast.Module) -> list[tuple[str, ast.FunctionDef]]:
    """Return (qualname, node) for every function, including methods."""
    out: list[tuple[str, ast.FunctionDef]] = []

    def walk(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qual = f"{prefix}{child.name}"
                out.append((qual, child))
                walk(child, qual + ".")
            elif isinstance(child, ast.ClassDef):
                walk(child, f"{prefix}{child.name}.")
            else:
                walk(child, prefix)

    walk(tree, "")
    return out


def _function_path(tree: ast.Module, qualname: str) -> ast.FunctionDef:
    for name, node in _find_functions(tree):
        if name == qualname:
            return node
    raise KeyError(qualname)


def generate_mutants(module: str) -> list[Mutant]:
    path = SRC / f"{module}.py"
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text)
    original_dump = ast.dump(tree)
    mutants: list[Mutant] = []
    for qualname, func in _find_functions(tree):
        if qualname.startswith("_") and "." not in qualname:
            # Keep private helpers: they are reachable through public calls and
            # a patch can touch them.  The leading underscore is not a reason to
            # drop a real fault site.
            pass
        collector = _Collector()
        collector.collect(func.body, qualname)
        seen: set[str] = set()
        for index, operator, description, _fn, replacement, line in collector.candidates:
            fresh = ast.parse(text)
            target_func = _function_path(fresh, qualname)
            # The collector numbered nodes from the first statement of the body.
            # Recreate the body traversal and replace exactly one node.
            target_func.body = _mutate_body(target_func.body, index, replacement)
            if ast.dump(fresh) == original_dump:
                continue
            ast.fix_missing_locations(fresh)
            source = ast.unparse(fresh) + "\n"
            if source in seen:
                continue
            try:
                compile(source, f"<mutant:{module}>", "exec")
            except SyntaxError:
                continue
            seen.add(source)
            digest = hashlib.sha256(source.encode("utf-8")).hexdigest()[:12]
            mutant_id = f"{module}.{qualname}.{operator}.{len(mutants) + 1:03d}"
            mutants.append(
                Mutant(
                    id=mutant_id,
                    module=module,
                    function=qualname,
                    operator=operator,
                    line=line,
                    description=description,
                    source=source,
                    source_sha256=digest,
                )
            )
    return mutants


def _offset_of_body(func: ast.FunctionDef) -> int:
    return 0


def _mutate_body(body: list[ast.stmt], target: int, replacement: ast.AST) -> list[ast.stmt]:
    """Replace one node in *body*, using the same pre-order as the collector."""
    counter = [0]
    out: list[ast.stmt] = []
    for stmt in body:
        out.append(_replace_in_statement(stmt, target, replacement, counter))
    return out


def _replace_in_statement(
    node: ast.AST, target: int, replacement: ast.AST, counter: list[int]
) -> ast.AST:
    if counter[0] == target:
        counter[0] += 1
        return replacement
    counter[0] += 1
    for field, value in list(ast.iter_fields(node)):
        if isinstance(value, list):
            setattr(
                node,
                field,
                [
                    _replace_in_statement(item, target, replacement, counter)
                    if isinstance(item, ast.AST)
                    else item
                    for item in value
                ],
            )
        elif isinstance(value, ast.AST):
            setattr(node, field, _replace_in_statement(value, target, replacement, counter))
    return node


def all_mutants() -> list[Mutant]:
    out: list[Mutant] = []
    for module in ["wrap", "interval", "semver", "deepmerge"]:
        out.extend(generate_mutants(module))
    return out


if __name__ == "__main__":
    mutants = all_mutants()
    print(f"total mutants: {len(mutants)}")
    by_function: dict[str, int] = {}
    by_operator: dict[str, int] = {}
    for m in mutants:
        key = f"{m.module}.{m.function}"
        by_function[key] = by_function.get(key, 0) + 1
        by_operator[m.operator] = by_operator.get(m.operator, 0) + 1
    for key in sorted(by_function):
        print(f"{key:45s} {by_function[key]:4d}")
    print("operators:", dict(sorted(by_operator.items())))
