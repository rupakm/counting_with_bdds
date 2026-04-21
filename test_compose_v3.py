"""Tests for compose_v3: per-L-profile ZDD crossings + alpha factorization.

v3 replaces the per-(prof_L, prof_U) Python recursive crossings
enumeration with a per-prof_L Graphillion ZDD (U-degrees unconstrained),
iterating each ZDD once to tabulate C's by (prof_U induced, alpha).
"""
from __future__ import annotations

import pytest

from compose import count_closed_tours_decomposed
from compose_v3 import count_closed_tours_v3


@pytest.mark.parametrize("rows,cols,expected", [(4, 4, 0), (5, 5, 0), (6, 6, 9862)])
def test_v3_matches_known_counts(rows, cols, expected):
    assert count_closed_tours_v3(rows, cols) == expected


def test_v3_matches_v1_on_small_boards():
    for (r, c) in [(4, 4), (5, 5), (6, 6)]:
        assert count_closed_tours_v3(r, c) == count_closed_tours_decomposed(r, c), (
            f"mismatch on {r}x{c}"
        )
