"""Horizontal-reflection symmetry helpers.

For a board with an even number of rows, the horizontal reflection
row r -> rows-1-r is an automorphism of the knight's graph that swaps
the lower half (rows 0..mid-1) with the upper half (rows mid..rows-1).

The upper half's path-structure counter is therefore just the lower
half's counter with every vertex relabeled via reflection.
"""
from __future__ import annotations

from collections import Counter


def reflect_vertex(v: int, rows: int, cols: int) -> int:
    r, c = divmod(v, cols)
    return (rows - 1 - r) * cols + c


def reflect_path_structure(
    P: frozenset[tuple[int, ...]],
    rows: int,
    cols: int,
) -> frozenset[tuple[int, ...]]:
    out = []
    for pair in P:
        ref = tuple(sorted(reflect_vertex(v, rows, cols) for v in pair))
        out.append(ref)
    return frozenset(out)


def upper_counter_by_reflection(
    lower_counter: Counter,
    rows: int,
    cols: int,
) -> Counter:
    result: Counter = Counter()
    for P, n in lower_counter.items():
        result[reflect_path_structure(P, rows, cols)] = n
    return result
