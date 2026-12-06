"""Non-destructive deep merging of JSON-like structures."""

from __future__ import annotations

import copy
from typing import Any

_LIST_MODES = frozenset({"replace", "append", "prepend"})


def merge(base: Any, override: Any, *, list_mode: str = "replace") -> Any:
    """Merge *override* into *base* and return a new value.

    Neither argument is mutated. Nested dicts merge recursively; lists follow
    *list_mode*; any other type in *override* wins outright.
    """
    if list_mode not in _LIST_MODES:
        raise ValueError(f"unknown list_mode: {list_mode!r}")

    if isinstance(base, dict) and isinstance(override, dict):
        result = {key: copy.deepcopy(value) for key, value in base.items()}
        for key, value in override.items():
            if key in result:
                result[key] = merge(result[key], value, list_mode=list_mode)
            else:
                result[key] = copy.deepcopy(value)
        return result

    if isinstance(base, list) and isinstance(override, list):
        if list_mode == "append":
            return copy.deepcopy(base) + copy.deepcopy(override)
        if list_mode == "prepend":
            return copy.deepcopy(override) + copy.deepcopy(base)
        return copy.deepcopy(override)

    return copy.deepcopy(override)
