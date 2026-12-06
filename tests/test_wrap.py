import pytest

from patchguard.wrap import char_width, display_width, wrap


def test_display_width_ascii():
    assert display_width("hello") == 5


def test_display_width_mixes_wide_and_narrow():
    assert display_width("ab中") == 4
    assert display_width("中文") == 4


def test_combining_mark_takes_no_column():
    assert char_width("\u0301") == 0
    assert display_width("e\u0301") == 1


def test_tab_expands_to_four_columns():
    assert char_width("\t") == 4


def test_wrap_basic_greedy():
    assert wrap("the quick brown fox", width=10) == ["the quick", "brown fox"]


def test_wrap_line_exactly_at_width_is_not_broken():
    assert wrap("abc def", width=7) == ["abc def"]


def test_wrap_respects_wide_characters():
    assert wrap("中中 中中", width=5) == ["中中", "中中"]
    assert wrap("中中 中中", width=4) == ["中中", "中中"]


def test_wrap_leaves_long_word_alone_by_default():
    assert wrap("abcdefghij", width=4) == ["abcdefghij"]


def test_wrap_breaks_long_words_on_request():
    assert wrap("abcdefghij", width=4, break_long_words=True) == [
        "abcd",
        "efgh",
        "ij",
    ]


def test_wrap_breaks_wide_word_by_display_width():
    assert wrap("中文中文", width=4, break_long_words=True) == ["中文", "中文"]


def test_wrap_preserves_hard_breaks():
    assert wrap("one\ntwo", width=20) == ["one", "two"]


def test_wrap_empty_and_blank_input():
    assert wrap("") == []
    assert wrap("   ") == [""]


def test_wrap_strips_padding_between_words():
    assert wrap("  a   b  ", width=20) == ["a b"]


def test_wrap_rejects_non_positive_width():
    with pytest.raises(ValueError):
        wrap("x", width=0)
