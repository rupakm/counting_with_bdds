"""Tests for compose_v4 (v3 + reflection symmetry)."""
from __future__ import annotations

import pytest

from compose import count_closed_tours_decomposed
from compose_v4 import count_closed_tours_v4


@pytest.mark.parametrize(
    "rows,cols,expected", [(4, 4, 0), (5, 5, 0), (6, 6, 9862)]
)
def test_v4_matches_known(rows, cols, expected):
    assert count_closed_tours_v4(rows, cols, n_workers=2) == expected


def test_v4_matches_v1_on_small_boards():
    for (r, c) in [(4, 4), (5, 5), (6, 6)]:
        assert count_closed_tours_v4(r, c, n_workers=2) == count_closed_tours_decomposed(
            r, c
        ), f"mismatch on {r}x{c}"


def test_v4_serial_matches_parallel():
    for (r, c) in [(4, 4), (6, 6)]:
        s = count_closed_tours_v4(r, c, n_workers=1)
        p = count_closed_tours_v4(r, c, n_workers=2)
        assert s == p, f"serial vs parallel mismatch on {r}x{c}"
