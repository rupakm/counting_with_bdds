"""Tests for parallel v3 composer."""
from __future__ import annotations

import pytest

from compose import count_closed_tours_decomposed
from compose_v3_parallel import count_closed_tours_v3_parallel


@pytest.mark.parametrize(
    "rows,cols,expected", [(4, 4, 0), (5, 5, 0), (6, 6, 9862)]
)
def test_parallel_v3_matches_known(rows, cols, expected):
    assert count_closed_tours_v3_parallel(rows, cols, n_workers=2) == expected


def test_parallel_v3_matches_v1_on_small_boards():
    for (r, c) in [(4, 4), (5, 5), (6, 6)]:
        assert count_closed_tours_v3_parallel(
            r, c, n_workers=2
        ) == count_closed_tours_decomposed(r, c), f"mismatch on {r}x{c}"
