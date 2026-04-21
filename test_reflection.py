"""Tests for reflection-symmetry helper on even-row boards."""
from __future__ import annotations

from reflection import (
    reflect_path_structure,
    reflect_vertex,
    upper_counter_by_reflection,
)
from half_tours import half_tour_structures, split_board


def test_reflect_vertex_8x8():
    # row 0 col 3 (vertex 3) reflects to row 7 col 3 (vertex 59) on 8x8.
    assert reflect_vertex(3, 8, 8) == 59


def test_reflect_vertex_fixed_row_on_odd_rows():
    # On 5x5 the middle row (row 2) reflects to itself.
    assert reflect_vertex(10, 5, 5) == 10  # row 2 col 0
    assert reflect_vertex(12, 5, 5) == 12  # row 2 col 2


def test_reflect_path_structure_preserves_singletons_and_pairs():
    # Path structure {(v,), (a, b)} reflects to {(reflect(v),), (reflect(a), reflect(b)) sorted}
    P = frozenset({(16,), (17, 23)})  # vertices on 8x8 row 2
    P_ref = reflect_path_structure(P, 8, 8)
    # 16=(2,0)->47=(5,0)? wait 8-1-2=5, so r=5 col=0 -> 40. Let me recompute.
    # 16 = row 2 col 0. reflect row 2 -> 8-1-2=5. vertex = 5*8+0 = 40.
    # 17 = row 2 col 1 -> 5*8+1 = 41.
    # 23 = row 2 col 7 -> 5*8+7 = 47.
    assert P_ref == frozenset({(40,), (41, 47)})


def test_upper_counter_by_reflection_matches_explicit_6x6():
    split = split_board(6, 6)
    lower = half_tour_structures(
        split.L_vertices, split.L_edges, split.interior_L, split.boundary_L
    )
    upper_reflected = upper_counter_by_reflection(lower, 6, 6)
    upper_explicit = half_tour_structures(
        split.U_vertices, split.U_edges, split.interior_U, split.boundary_U
    )
    assert upper_reflected == upper_explicit
