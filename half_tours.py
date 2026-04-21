"""Half-tour enumeration on a horizontal strip of the knight's graph.

Following McKay (1997): a closed knight's tour on an r x c board
decomposes into (lower half-tour) + (crossing edges) + (upper
half-tour). A half-tour is a set of vertex-disjoint simple paths
(trivial paths = isolated vertices allowed) that covers every square
of its strip, with the path endpoints confined to the boundary rows.

We build a ZDD (via Graphillion) of every valid half-tour on a strip,
then iterate the ZDD to group half-tours by their *path structure*
(the multiset of endpoint pairs). The structure determines exactly
how the half-tour connects to the rest of the board, which is what
composition needs.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from graphillion import GraphSet

from knight_graph import knight_edges


@dataclass(frozen=True)
class BoardSplit:
    L_vertices: frozenset[int]
    U_vertices: frozenset[int]
    L_edges: tuple[tuple[int, int], ...]
    U_edges: tuple[tuple[int, int], ...]
    crossing: tuple[tuple[int, int], ...]
    interior_L: frozenset[int]
    boundary_L: frozenset[int]
    interior_U: frozenset[int]
    boundary_U: frozenset[int]


def split_board(rows: int, cols: int) -> BoardSplit:
    """Split an r x c knight's graph into two halves at the horizontal midline."""
    mid = rows // 2
    def in_L(v: int) -> bool:
        return v // cols < mid

    L_vertices = {v for v in range(rows * cols) if in_L(v)}
    U_vertices = set(range(rows * cols)) - L_vertices

    edges = knight_edges(rows, cols)
    L_edges = tuple(e for e in edges if in_L(e[0]) and in_L(e[1]))
    U_edges = tuple(e for e in edges if not in_L(e[0]) and not in_L(e[1]))
    crossing = tuple(e for e in edges if in_L(e[0]) != in_L(e[1]))

    boundary_L = {v for e in crossing for v in e if in_L(v)}
    boundary_U = {v for e in crossing for v in e if not in_L(v)}
    interior_L = L_vertices - boundary_L
    interior_U = U_vertices - boundary_U

    return BoardSplit(
        L_vertices=frozenset(L_vertices),
        U_vertices=frozenset(U_vertices),
        L_edges=L_edges,
        U_edges=U_edges,
        crossing=crossing,
        interior_L=frozenset(interior_L),
        boundary_L=frozenset(boundary_L),
        interior_U=frozenset(interior_U),
        boundary_U=frozenset(boundary_U),
    )


def path_structure(
    vertices: set[int],
    edges: list[tuple[int, int]] | tuple[tuple[int, int], ...],
    boundary: set[int] | frozenset[int],
) -> frozenset[tuple[int, ...]]:
    """Compute the path structure of a half-tour.

    Each connected component is expected to be a simple path or an
    isolated vertex. For each component we emit a tuple of its 1 or 2
    endpoints (degree <= 1 vertices in that component) in sorted order.
    Endpoints must lie in `boundary`; we do not re-check that here --
    the caller is expected to pass only valid half-tours.
    """
    adj: dict[int, list[int]] = {v: [] for v in vertices}
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)

    visited: set[int] = set()
    structure: list[tuple[int, ...]] = []
    for start in vertices:
        if start in visited:
            continue
        comp: list[int] = []
        stack = [start]
        while stack:
            x = stack.pop()
            if x in visited:
                continue
            visited.add(x)
            comp.append(x)
            for y in adj[x]:
                if y not in visited:
                    stack.append(y)
        endpoints = tuple(sorted(v for v in comp if len(adj[v]) <= 1))
        structure.append(endpoints)
    return frozenset(structure)


def half_tour_structures(
    vertices: set[int] | frozenset[int],
    edges: list[tuple[int, int]] | tuple[tuple[int, int], ...],
    interior: set[int] | frozenset[int],
    boundary: set[int] | frozenset[int],
) -> Counter:
    """Group valid half-tours by path structure.

    Builds a ZDD of forests whose vertex degrees satisfy
    interior -> 2, boundary -> {0, 1, 2}, then iterates the ZDD to bin
    each half-tour by its path structure.
    """
    if not edges:
        if not interior:
            # Only boundary vertices, no edges: a single half-tour of
            # isolated vertices.
            return Counter({frozenset((v,) for v in vertices): 1})
        # Interior vertices need degree 2 but no edges exist.
        return Counter()

    GraphSet.set_universe(list(edges))
    degree_constraints: dict[int, object] = {v: 2 for v in interior}
    for v in boundary:
        degree_constraints[v] = range(3)

    zdd = GraphSet.graphs(
        degree_constraints=degree_constraints,
        no_loop=True,
    )

    counter: Counter = Counter()
    vertices_set = set(vertices)
    for edge_subset in zdd:
        counter[path_structure(vertices_set, edge_subset, boundary)] += 1
    return counter
