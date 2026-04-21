"""Tests for compose v5 (pi_path factorization)."""
from __future__ import annotations

import pytest

from compose import count_closed_tours_decomposed
from compose_v5 import (
    count_closed_tours_v5,
    path_structure_of_alpha_betaL,
    single_cycle_on_vmatch_u,
)


def test_path_structure_simple_path():
    # V_match_L = {0}, V_match_U = {1, 2}. alpha = {(0,1),(0,2)} -- deg 2 at 0.
    # Wait, alpha is matching: each vertex has deg 1. So alpha = {(0,1)} only,
    # but then vertex 2 has no alpha edge.
    # Let's use: alpha = {(0,1),(2,3)} where 0,2 in V_match_L, 1,3 in V_match_U.
    # beta_L = {} (but beta_L must be a matching on V_match_L; 2 vertices -> 1 pair)
    # beta_L = {(0,2)}. Then (alpha + beta_L) = {(0,1),(2,3),(0,2)}.
    # Walk from 1: 1-0-2-3. Path endpoints (1, 3). pi_path = {(1,3)}.
    has_c, pi = path_structure_of_alpha_betaL(
        alpha=frozenset({(0, 1), (2, 3)}),
        beta_L=frozenset({(0, 2)}),
        V_match_L=frozenset({0, 2}),
        V_match_U=frozenset({1, 3}),
    )
    assert has_c is False
    assert pi == frozenset({(1, 3)})


def test_path_structure_detects_interior_cycle():
    # V_match_L = {0,1,2,3}, V_match_U = {4, 5}.
    # alpha = {(0,1),(2,3),(4,5)} -- matching on V_match.
    # beta_L = {(0,2),(1,3)}. Adds edges.
    # Graph: (0-1) (2-3) (4-5) (0-2) (1-3). Consider components:
    #   4-5 component: path with both endpoints in V_match_U -> pi_path entry.
    #   0-1-3-2-0: cycle entirely in V_match_L. has_cycle = True.
    has_c, pi = path_structure_of_alpha_betaL(
        alpha=frozenset({(0, 1), (2, 3), (4, 5)}),
        beta_L=frozenset({(0, 2), (1, 3)}),
        V_match_L=frozenset({0, 1, 2, 3}),
        V_match_U=frozenset({4, 5}),
    )
    assert has_c is True


def test_single_cycle_4vertex():
    assert single_cycle_on_vmatch_u(
        V_match_U=frozenset({0, 1, 2, 3}),
        pi_path=frozenset({(0, 1), (2, 3)}),
        beta_U=frozenset({(0, 2), (1, 3)}),
    ) is True


def test_single_cycle_two_2cycles_false():
    assert single_cycle_on_vmatch_u(
        V_match_U=frozenset({0, 1, 2, 3}),
        pi_path=frozenset({(0, 1), (2, 3)}),
        beta_U=frozenset({(0, 1), (2, 3)}),
    ) is False


@pytest.mark.parametrize(
    "rows,cols,expected", [(4, 4, 0), (5, 5, 0), (6, 6, 9862)]
)
def test_v5_matches_known(rows, cols, expected):
    assert count_closed_tours_v5(rows, cols, n_workers=2) == expected


def test_v5_matches_v1_small_boards():
    for (r, c) in [(4, 4), (5, 5), (6, 6)]:
        assert count_closed_tours_v5(r, c, n_workers=2) == count_closed_tours_decomposed(
            r, c
        ), f"mismatch on {r}x{c}"
