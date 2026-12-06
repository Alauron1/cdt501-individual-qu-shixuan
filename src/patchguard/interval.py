"""Half-open interval arithmetic.

An interval is a ``(start, end)`` tuple denoting ``[start, end)``. Zero-length
intervals are legal as input but carry no measure and are dropped when merging.
"""

from __future__ import annotations

from collections.abc import Iterable

Interval = tuple[float, float]


def _checked(interval: Interval) -> Interval:
    start, end = interval
    if start > end:
        raise ValueError(f"interval start {start} is after end {end}")
    return (start, end)


def merge(intervals: Iterable[Interval]) -> list[Interval]:
    """Return the sorted, merged union of *intervals*.

    Touching intervals are merged: ``[1, 2)`` and ``[2, 3)`` become ``[1, 3)``.
    """
    items = sorted(_checked(iv) for iv in intervals)
    merged: list[Interval] = []

    for start, end in items:
        if start == end:
            continue
        if merged and start <= merged[-1][1]:
            prev_start, prev_end = merged[-1]
            if end > prev_end:
                merged[-1] = (prev_start, end)
        else:
            merged.append((start, end))
    return merged


def intersect(left: Interval, right: Interval) -> Interval | None:
    """Return the overlap of two intervals, or ``None`` when they are disjoint."""
    a_start, a_end = _checked(left)
    b_start, b_end = _checked(right)
    start = max(a_start, b_start)
    end = min(a_end, b_end)
    return (start, end) if start < end else None


def total_length(intervals: Iterable[Interval]) -> float:
    """Total measure covered by *intervals*, counting overlaps once."""
    return sum(end - start for start, end in merge(intervals))
