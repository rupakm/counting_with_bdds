import pytest

from knight_graph import knight_edges, square_index


def test_square_index_is_row_major():
    assert square_index(0, 0, cols=8) == 0
    assert square_index(0, 7, cols=8) == 7
    assert square_index(1, 0, cols=8) == 8
    assert square_index(7, 7, cols=8) == 63


def test_edges_are_undirected_no_duplicates():
    edges = knight_edges(8, 8)
    seen = set()
    for u, v in edges:
        assert u != v
        key = frozenset((u, v))
        assert key not in seen, f"duplicate edge {(u, v)}"
        seen.add(key)


def test_edges_are_sorted_lo_hi():
    for u, v in knight_edges(8, 8):
        assert u < v, f"edge {(u, v)} not in (lo, hi) order"


def test_every_edge_is_a_legal_knight_move():
    for rows, cols in [(8, 8), (6, 6), (4, 4), (3, 4)]:
        for u, v in knight_edges(rows, cols):
            ur, uc = divmod(u, cols)
            vr, vc = divmod(v, cols)
            dr = abs(ur - vr)
            dc = abs(uc - vc)
            assert {dr, dc} == {1, 2}, f"({ur,uc})-({vr,vc}) not knight move"


def test_3x3_edges_exclude_center():
    edges = knight_edges(3, 3)
    center = square_index(1, 1, cols=3)
    for u, v in edges:
        assert u != center and v != center


def test_3x3_has_eight_undirected_edges():
    # Each non-center square has exactly 2 knight moves, all to
    # non-center squares. 8 squares * 2 moves / 2 (undirected) = 8.
    assert len(knight_edges(3, 3)) == 8


def test_8x8_knight_graph_has_168_edges():
    # Classic result: the knight's graph on an 8x8 board has 168 edges.
    assert len(knight_edges(8, 8)) == 168


def test_4x4_edges_positive_but_no_closed_tour_exists():
    # 4x4 knight's graph has edges, but it's known to admit no
    # closed tour. We just check the graph isn't empty here; the
    # zero-tour check lives in the counting tests.
    assert len(knight_edges(4, 4)) > 0
