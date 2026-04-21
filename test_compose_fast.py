"""Tests for compose_fast bitmask single-cycle check."""
from __future__ import annotations

from compose_fast import canonicalize_matching, single_cycle_fast


def test_single_4cycle():
    # π = {(0,1),(2,3)}, β = {(0,2),(1,3)}. Union = 4-cycle.
    assert single_cycle_fast(4, ((0, 1), (2, 3)), ((0, 2), (1, 3))) is True


def test_two_2cycles_parallel_edges():
    # π = β = {(0,1),(2,3)}. Union has parallel edges -> two 2-cycles.
    assert single_cycle_fast(4, ((0, 1), (2, 3)), ((0, 1), (2, 3))) is False


def test_canonicalize_maps_vertex_labels_to_indices():
    v_to_i = {17: 0, 23: 1, 40: 2, 47: 3}
    edges = frozenset({(17, 40), (23, 47)})
    out = canonicalize_matching(edges, v_to_i)
    assert out == ((0, 2), (1, 3))


def test_empty_n_returns_false():
    assert single_cycle_fast(0, (), ()) is False


def test_single_6cycle_labelled():
    # 6 vertices indexed 0..5.
    # β = {(0,1),(2,3),(4,5)}, π = {(1,2),(3,4),(5,0)}.
    # Union cycle: 0-1-2-3-4-5-0.
    assert single_cycle_fast(
        6,
        ((1, 2), (3, 4), (0, 5)),
        ((0, 1), (2, 3), (4, 5)),
    ) is True


def test_two_3cycles_impossible_due_to_bipartite():
    # In a 2-regular multigraph on 6 vertices with two matchings, cycles
    # must alternate matchings and have even length. Two 3-cycles would
    # violate bipartite-like structure. We test: π = {(0,1),(2,3),(4,5)},
    # β = {(0,1),(2,3),(4,5)} -> three 2-cycles, not single cycle.
    assert single_cycle_fast(
        6,
        ((0, 1), (2, 3), (4, 5)),
        ((0, 1), (2, 3), (4, 5)),
    ) is False


def test_two_disjoint_2cycles_sixvert():
    # π = {(0,1),(2,3),(4,5)}, β = {(0,2),(1,3),(4,5)} -> components:
    #   {0,1,2,3} 4-cycle and {4,5} 2-cycle. Two components.
    assert single_cycle_fast(
        6,
        ((0, 1), (2, 3), (4, 5)),
        ((0, 2), (1, 3), (4, 5)),
    ) is False
