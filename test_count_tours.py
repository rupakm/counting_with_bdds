from count_tours import count_closed_tours


def test_4x4_has_zero_closed_tours():
    # No closed knight's tour exists on a 4x4 board.
    assert count_closed_tours(4, 4) == 0


def test_5x5_has_zero_closed_tours():
    # 5x5 knight's graph is bipartite with |B|=13, |W|=12; no Ham cycle.
    assert count_closed_tours(5, 5) == 0


def test_6x6_has_9862_undirected_closed_tours():
    # OEIS A001230: a(3) = 9862 undirected closed tours on 6x6.
    assert count_closed_tours(6, 6) == 9862
