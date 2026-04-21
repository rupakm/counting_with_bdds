"""Tests for composing two half-tour counters + crossing edges."""

from compose import (
    count_closed_tours_decomposed,
    count_crossings_forming_single_cycle,
    required_crossing_degrees,
)
from count_tours import count_closed_tours


def test_required_crossing_degrees_reads_endpoint_multiplicities():
    # Path structure: path (0, 3); trivial at 1; interior at 2 (absent).
    structure = frozenset({(0, 3), (1,)})
    boundary = {0, 1, 2, 3}
    req = required_crossing_degrees(structure, boundary)
    assert req == {0: 1, 1: 2, 2: 0, 3: 1}


def test_count_crossings_trivial_one_crossing_forms_cycle():
    # Two "halves" each with a single non-trivial path (0,1) and (2,3).
    # Crossing edges needed: 0->2 and 1->3 (or 0->3 and 1->2).
    #
    # P_L = {(0, 1)}: endpoints 0, 1, both need exactly 1 crossing.
    # P_U = {(2, 3)}: endpoints 2, 3, both need exactly 1 crossing.
    # Crossings available: (0, 2), (0, 3), (1, 2), (1, 3).
    # Valid 2-crossing subsets with correct degrees:
    #   {(0,2), (1,3)} -> M = (0-1) + (2-3) + (0-2) + (1-3): single 4-cycle YES
    #   {(0,3), (1,2)} -> M = (0-1) + (2-3) + (0-3) + (1-2): single 4-cycle YES
    # So exactly 2 crossings sets produce a single cycle.
    P_L = frozenset({(0, 1)})
    P_U = frozenset({(2, 3)})
    crossings = [(0, 2), (0, 3), (1, 2), (1, 3)]
    boundary_L = {0, 1}
    boundary_U = {2, 3}
    n = count_crossings_forming_single_cycle(
        P_L, P_U, crossings, boundary_L, boundary_U
    )
    assert n == 2


def test_count_crossings_mismatched_degrees_gives_zero():
    # P_L has trivial at 0 (needs 2 crossings), but only 1 crossing edge
    # touches 0. No valid subset.
    P_L = frozenset({(0,), (1,)})
    P_U = frozenset({(2, 3)})
    crossings = [(0, 2), (1, 3)]
    assert count_crossings_forming_single_cycle(
        P_L, P_U, crossings, boundary_L={0, 1}, boundary_U={2, 3}
    ) == 0


def test_full_pipeline_on_4x4_has_zero_tours():
    assert count_closed_tours_decomposed(4, 4) == 0


def test_full_pipeline_on_5x5_has_zero_tours():
    assert count_closed_tours_decomposed(5, 5) == 0


def test_full_pipeline_on_6x6_matches_known_9862():
    assert count_closed_tours_decomposed(6, 6) == 9862


def test_decomposed_matches_monolithic_oracle_on_small_boards():
    # Guard against regressions in the profile-bucketing / composition
    # pipeline by comparing against the monolithic Graphillion counter,
    # which we trust on small boards.
    for rows, cols in [(4, 4), (5, 5), (6, 6)]:
        assert count_closed_tours_decomposed(rows, cols) == count_closed_tours(
            rows, cols
        ), f"mismatch on {rows}x{cols}"
