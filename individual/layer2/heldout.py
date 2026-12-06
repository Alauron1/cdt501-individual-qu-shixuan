"""Held-out behavioural cases for the Layer 2 study.

These cases were written from the module docstrings and the public API, not
from the repository test suite.  They are hashed in ``manifest.json`` before
the mutation run, so the same cases are used for every evaluated suite.

A case raises ``AssertionError`` when the behaviour is wrong.  The runner treats
any exception as a failure, which is the same convention used for a test.
"""

from __future__ import annotations

from patchguard.deepmerge import merge as deep_merge
from patchguard.interval import intersect, merge as merge_intervals, total_length
from patchguard.semver import bump, compare, parse
from patchguard.wrap import char_width, display_width, wrap


def case_wrap_tab() -> None:
    assert display_width("a\tb") == 6


def case_wrap_fullwidth_latin() -> None:
    assert display_width("\uff21\uff22") == 4


def case_wrap_exact_fit() -> None:
    assert wrap("alpha beta gamma", width=11) == ["alpha beta", "gamma"]


def case_wrap_mixed_wide() -> None:
    assert wrap("\u4e2da \u4e2db", width=4) == ["\u4e2da", "\u4e2db"]


def case_wrap_blank_line() -> None:
    assert wrap("one two\n\nthree", width=20) == ["one two", "", "three"]


def case_wrap_break_long_ascii() -> None:
    assert wrap("abcdef", width=3, break_long_words=True) == ["abc", "def"]


def case_interval_zero_at_touch() -> None:
    assert merge_intervals([(0, 1), (1, 1), (1, 2)]) == [(0, 2)]


def case_interval_contained_and_gap() -> None:
    assert merge_intervals([(1, 4), (2, 3), (5, 6)]) == [(1, 4), (5, 6)]


def case_interval_intersect_containment() -> None:
    assert intersect((0, 10), (2, 8)) == (2, 8)


def case_interval_intersect_zero_length() -> None:
    assert intersect((1, 1), (0, 2)) is None


def case_interval_total_touching() -> None:
    assert total_length([(0, 2), (2, 4), (5, 6)]) == 5


def case_interval_negative() -> None:
    assert merge_intervals([(-2, -1), (-1, 0)]) == [(-2, 0)]


def case_semver_zero() -> None:
    version = parse("0.0.0")
    assert (version.major, version.minor, version.patch) == (0, 0, 0)
    assert str(version) == "0.0.0"


def case_semver_prerelease_zero() -> None:
    version = parse("1.2.3-alpha.0")
    assert version.prerelease == ("alpha", "0")


def case_semver_build_leading_zero() -> None:
    version = parse("1.2.3+build.01")
    assert version.build == ("build", "01")


def case_semver_shorter_prerelease() -> None:
    assert compare(parse("1.0.0-alpha"), parse("1.0.0-alpha.0")) == -1


def case_semver_numeric_before_alpha() -> None:
    assert compare(parse("1.0.0-alpha.1"), parse("1.0.0-alpha.beta")) == -1


def case_semver_bump_minor_rollover() -> None:
    assert str(bump(parse("0.9.9"), "minor")) == "0.10.0"


def case_semver_compare_patch() -> None:
    assert compare(parse("2.0.9"), parse("2.1.0")) == -1


def case_deepmerge_prepend_nested() -> None:
    result = deep_merge({"x": {"y": [1]}}, {"x": {"y": [2]}}, list_mode="prepend")
    assert result == {"x": {"y": [2, 1]}}


def case_deepmerge_append_nested() -> None:
    result = deep_merge({"x": {"y": [1]}}, {"x": {"y": [2]}}, list_mode="append")
    assert result == {"x": {"y": [1, 2]}}


def case_deepmerge_preserve_base_keys() -> None:
    assert deep_merge({"a": 1}, {"b": 2}) == {"a": 1, "b": 2}


def case_deepmerge_type_mismatch() -> None:
    assert deep_merge({"a": [1]}, {"a": "x"}) == {"a": "x"}


def case_deepmerge_empty_prepend() -> None:
    assert deep_merge({}, {}, list_mode="prepend") == {}


def case_deepmerge_nested_merge() -> None:
    result = deep_merge({"a": {"b": 1}}, {"a": {"b": 2, "c": 3}})
    assert result == {"a": {"b": 2, "c": 3}}


CASES = [
    (name, obj)
    for name, obj in sorted(globals().items())
    if name.startswith("case_") and callable(obj)
]
