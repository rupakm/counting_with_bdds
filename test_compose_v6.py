"""Tests for compose v6 (bitmask + S[pi] cache)."""
from __future__ import annotations

import pytest

from checkpoint import load_checkpoint, save_checkpoint
from compose import count_closed_tours_decomposed
from compose_v6 import (
    _enumerate_complementary_matchings,
    count_closed_tours_v6,
)


def test_enumerate_complementary_4verts():
    # β = {(0,1),(2,3)} on 4 vertices. Complementary π's forming a 4-cycle.
    res = list(_enumerate_complementary_matchings(4, ((0, 1), (2, 3))))
    assert len(res) == 2
    assert frozenset(res) == frozenset({((0, 2), (1, 3)), ((0, 3), (1, 2))})


def test_enumerate_complementary_6verts_count():
    # β = {(0,1),(2,3),(4,5)} on 6 vertices. Complementary π count =
    # (k-1)! * 2^(k-1) with k=3 -> 2! * 4 = 8.
    res = list(_enumerate_complementary_matchings(6, ((0, 1), (2, 3), (4, 5))))
    assert len(res) == 8


@pytest.mark.parametrize(
    "rows,cols,expected", [(4, 4, 0), (5, 5, 0), (6, 6, 9862)]
)
def test_v6_matches_known(rows, cols, expected):
    assert count_closed_tours_v6(rows, cols, n_workers=2) == expected


def test_v6_matches_v1_small_boards():
    for (r, c) in [(4, 4), (5, 5), (6, 6)]:
        assert count_closed_tours_v6(r, c, n_workers=2) == count_closed_tours_decomposed(
            r, c
        ), f"mismatch on {r}x{c}"


def test_v6_writes_checkpoint_on_completion(tmp_path):
    ckpt = tmp_path / "ck.pkl"
    total = count_closed_tours_v6(
        6, 6, n_workers=2, checkpoint_path=str(ckpt)
    )
    assert total == 9862
    c = load_checkpoint(str(ckpt))
    assert c is not None
    assert c.partial == 9862
    assert len(c.done) > 0


def test_v6_resumes_from_checkpoint(tmp_path):
    ckpt = tmp_path / "ck.pkl"
    count_closed_tours_v6(6, 6, n_workers=2, checkpoint_path=str(ckpt))
    c = load_checkpoint(str(ckpt))
    save_checkpoint(str(ckpt), c.done, 12345, c.meta)
    total = count_closed_tours_v6(
        6, 6, n_workers=2, checkpoint_path=str(ckpt)
    )
    assert total == 12345
