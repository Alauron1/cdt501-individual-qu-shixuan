import pytest

from patchguard.interval import intersect, merge, total_length


def test_merge_sorts_disjoint_intervals():
    assert merge([(5, 6), (1, 2)]) == [(1, 2), (5, 6)]


def test_merge_joins_touching_intervals():
    assert merge([(1, 2), (2, 3)]) == [(1, 3)]


def test_merge_swallows_contained_interval():
    assert merge([(1, 10), (3, 4)]) == [(1, 10)]


def test_merge_extends_overlapping_interval():
    assert merge([(1, 5), (3, 8)]) == [(1, 8)]


def test_merge_drops_zero_length_intervals():
    assert merge([(2, 2)]) == []
    assert merge([(1, 2), (2, 2), (2, 3)]) == [(1, 3)]


def test_merge_empty_input():
    assert merge([]) == []


def test_merge_does_not_mutate_input():
    data = [(1, 5), (2, 3)]
    merge(data)
    assert data == [(1, 5), (2, 3)]


def test_merge_rejects_reversed_interval():
    with pytest.raises(ValueError):
        merge([(5, 1)])


def test_intersect_overlap():
    assert intersect((1, 5), (3, 8)) == (3, 5)


def test_intersect_touching_is_empty():
    assert intersect((1, 2), (2, 3)) is None


def test_intersect_disjoint():
    assert intersect((1, 2), (5, 6)) is None


def test_total_length_counts_overlap_once():
    assert total_length([(1, 5), (3, 8)]) == 7
    assert total_length([]) == 0
