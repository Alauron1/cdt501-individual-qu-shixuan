import pytest

from patchguard.deepmerge import merge


def test_merge_flat_dicts():
    assert merge({"a": 1, "b": 2}, {"b": 3}) == {"a": 1, "b": 3}


def test_merge_recurses_into_nested_dicts():
    base = {"db": {"host": "local", "port": 5432}}
    override = {"db": {"port": 6543}}
    assert merge(base, override) == {"db": {"host": "local", "port": 6543}}


def test_merge_does_not_mutate_inputs():
    base = {"db": {"host": "local"}, "tags": ["a"]}
    override = {"db": {"host": "remote"}, "tags": ["b"]}
    base_snapshot = {"db": {"host": "local"}, "tags": ["a"]}
    override_snapshot = {"db": {"host": "remote"}, "tags": ["b"]}
    merge(base, override)
    assert base == base_snapshot
    assert override == override_snapshot


def test_lists_replace_by_default():
    assert merge({"tags": ["a", "b"]}, {"tags": ["c"]}) == {"tags": ["c"]}


def test_lists_append():
    result = merge({"tags": ["a"]}, {"tags": ["b"]}, list_mode="append")
    assert result == {"tags": ["a", "b"]}


def test_lists_prepend():
    result = merge({"tags": ["a"]}, {"tags": ["b"]}, list_mode="prepend")
    assert result == {"tags": ["b", "a"]}


def test_scalar_overrides_container():
    assert merge({"a": {"x": 1}}, {"a": 5}) == {"a": 5}
    assert merge({"a": 5}, {"a": {"x": 1}}) == {"a": {"x": 1}}


def test_none_overrides():
    assert merge({"a": 1}, {"a": None}) == {"a": None}


def test_new_keys_are_copied():
    nested = {"deep": [1, 2]}
    result = merge({}, {"new": nested})
    nested["deep"].append(3)
    assert result == {"new": {"deep": [1, 2]}}


def test_unknown_list_mode_rejected():
    with pytest.raises(ValueError):
        merge({}, {}, list_mode="zip")
