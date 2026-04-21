"""Knight's-move graph on an r x c board.

Squares are numbered row-major, 0-based, in (row, col) → row*cols + col.
`knight_edges` returns the undirected edge set; each edge is a (lo, hi) pair
with lo < hi so it is canonical for ZDD edge-variable enumeration.
"""

from __future__ import annotations

KNIGHT_MOVES = [
    (-2, -1), (-2, 1), (-1, -2), (-1, 2),
    (1, -2), (1, 2), (2, -1), (2, 1),
]


def square_index(row: int, col: int, cols: int) -> int:
    return row * cols + col


def knight_edges(rows: int, cols: int) -> list[tuple[int, int]]:
    edges: list[tuple[int, int]] = []
    for r in range(rows):
        for c in range(cols):
            u = square_index(r, c, cols)
            for dr, dc in KNIGHT_MOVES:
                nr, nc = r + dr, c + dc
                if 0 <= nr < rows and 0 <= nc < cols:
                    v = square_index(nr, nc, cols)
                    if u < v:
                        edges.append((u, v))
    return edges
