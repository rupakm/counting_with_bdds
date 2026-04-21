"""Tests for half-tour enumeration on small boards.

A half-tour is a subgraph of the knight-move graph restricted to a
strip of rows, which forms a disjoint union of simple paths covering
every vertex, with interior vertices (no edges to the other half)
forced to degree 2 and boundary vertices allowed degree 0/1/2.

Each half-tour has a "path structure" = multiset of endpoint pairs
(isolated boundary vertex = trivial singleton path).
"""
from collections import Counter

from half_tours import (
    half_tour_structures,
    path_structure,
    split_board,
)


def test_split_board_8x8_matches_mckay():
    split = split_board(8, 8)
    assert len(split.L_edges) == 64
    assert len(split.U_edges) == 64
    assert len(split.crossing) == 40
    assert len(split.interior_L) == 16  # rows 0, 1
    assert len(split.boundary_L) == 16  # rows 2, 3


def test_path_structure_single_edge():
    # Vertices 0-1 connected by one edge, both are boundary vertices.
    struct = path_structure({0, 1}, [(0, 1)], boundary={0, 1})
    assert struct == frozenset({(0, 1)})


def test_path_structure_isolated_boundary_vertex():
    # No edges; two isolated boundary vertices -> two trivial paths.
    struct = path_structure({0, 1}, [], boundary={0, 1})
    assert struct == frozenset({(0,), (1,)})


def test_path_structure_three_vertex_path():
    # Path 0-1-2, endpoints 0 and 2 in boundary, interior 1.
    struct = path_structure({0, 1, 2}, [(0, 1), (1, 2)], boundary={0, 2})
    assert struct == frozenset({(0, 2)})


def test_half_tours_edgeless_fast_path_returns_all_trivial():
    # Covers the no-edges / no-interior branch directly.
    result = half_tour_structures(
        vertices={10, 20, 30},
        edges=[],
        interior=set(),
        boundary={10, 20, 30},
    )
    expected = frozenset({(10,), (20,), (30,)})
    assert result == Counter({expected: 1})


def test_half_tours_edgeless_with_interior_returns_empty():
    # Interior vertices must have degree 2; impossible with no edges.
    assert half_tour_structures(
        vertices={0, 1}, edges=[], interior={0}, boundary={1}
    ) == Counter()


def test_half_tours_on_2x4_strip_have_no_interior_so_every_subset_is_trivial():
    # 2-row strip: every vertex is boundary (they all can reach "out").
    # We choose edges = empty, so the only half-tour is all isolated.
    struct_counts = half_tour_structures(
        vertices={0, 1, 2, 3},
        edges=[],
        interior=set(),
        boundary={0, 1, 2, 3},
    )
    # One half-tour: all four vertices as trivial paths.
    expected = frozenset({(0,), (1,), (2,), (3,)})
    assert struct_counts == Counter({expected: 1})


def test_half_tours_on_triangle_path_strip():
    # Edges 0-1, 1-2 form a P_3. Interior = {1}, boundary = {0, 2}.
    # Interior vertex must have degree 2 -> both edges included.
    # That produces a single path (0, 2).
    struct_counts = half_tour_structures(
        vertices={0, 1, 2},
        edges=[(0, 1), (1, 2)],
        interior={1},
        boundary={0, 2},
    )
    assert struct_counts == Counter({frozenset({(0, 2)}): 1})


def test_half_tours_on_path_with_no_valid_cover_is_empty():
    # Single edge 0-1, vertex 0 interior (degree-2 impossible with one edge).
    struct_counts = half_tour_structures(
        vertices={0, 1},
        edges=[(0, 1)],
        interior={0},
        boundary={1},
    )
    assert struct_counts == Counter()


def test_half_tours_on_square_with_two_paths_or_one():
    # Square: vertices 0,1,2,3; edges 0-1, 1-2, 2-3, 3-0. All boundary.
    # Forests with max-deg-2 and no cycle:
    # Forests on the square's 4 edges (2^4=16 subsets); excluding
    # the full cycle gives 15, but we also exclude any subset where
    # a vertex has degree 3+ (impossible here, max deg is 2 per vertex).
    # Each valid half-tour has 0..3 edges chosen with at least one
    # vertex removed from any 4-cycle.
    #
    # We won't enumerate all; just verify the count matches naive brute
    # force.
    verts = {0, 1, 2, 3}
    edges = [(0, 1), (1, 2), (2, 3), (0, 3)]
    result = half_tour_structures(
        vertices=verts, edges=edges, interior=set(), boundary=verts
    )
    # Brute-force oracle
    from itertools import combinations

    def is_forest_max_deg_2(subset):
        deg = {v: 0 for v in verts}
        for u, v in subset:
            deg[u] += 1
            deg[v] += 1
            if deg[u] > 2 or deg[v] > 2:
                return False
        # Check acyclic via union-find
        parent = {v: v for v in verts}
        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for u, v in subset:
            ru, rv = find(u), find(v)
            if ru == rv:
                return False
            parent[ru] = rv
        return True

    oracle = 0
    for k in range(5):
        for subset in combinations(edges, k):
            if is_forest_max_deg_2(subset):
                oracle += 1
    assert sum(result.values()) == oracle
