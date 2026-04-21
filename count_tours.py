"""Monolithic ZDD tour counter -- reference implementation, small boards only.

Builds the ZDD of all Hamiltonian cycles of the knight's graph and
reports its satisfying-assignment count. This is the direct
edge-variable analogue of Löbbing & Wegener's (1996) formulation and
gives the correct count, but Graphillion's ZDD for the 8x8 knight's
graph does not fit in a few gigabytes. Up through 6x6 it is fast;
for 7x7 and above, use `compose.count_closed_tours_decomposed`.
"""

from __future__ import annotations

from graphillion import GraphSet

from knight_graph import knight_edges


def count_closed_tours(rows: int, cols: int) -> int:
    edges = knight_edges(rows, cols)
    if not edges:
        return 0
    GraphSet.set_universe(edges)
    return GraphSet.cycles(is_hamilton=True).len()
