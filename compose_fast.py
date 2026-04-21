"""Fast bitmask-based single-cycle check for compose v5 inner loop.

Represents V_match_U as indexed 0..n-1 and edges as (i, j) tuples with
i < j. Skips the dict + BFS of the reference implementation.
"""
from __future__ import annotations


def canonicalize_matching(
    edges: frozenset[tuple[int, int]],
    v_to_i: dict[int, int],
) -> tuple[tuple[int, int], ...]:
    """Map a vertex-labelled matching to canonical-index (i, j) pairs with
    i < j, returned as a sorted tuple for hashing.
    """
    out: list[tuple[int, int]] = []
    for u, v in edges:
        iu, iv = v_to_i[u], v_to_i[v]
        if iu > iv:
            iu, iv = iv, iu
        out.append((iu, iv))
    out.sort()
    return tuple(out)


def single_cycle_fast(
    n: int,
    pi_edges: tuple[tuple[int, int], ...],
    beta_edges: tuple[tuple[int, int], ...],
) -> bool:
    """True iff (pi_edges + beta_edges) forms a single n-cycle on
    vertex set {0, ..., n-1}. Both inputs must be perfect matchings on
    n vertices (so n must be even and |pi_edges| = |beta_edges| = n/2).
    """
    if n == 0:
        return False
    # adj[i] will hold up to 2 neighbors. Pre-size.
    adj_a = [-1] * n
    adj_b = [-1] * n
    for (i, j) in pi_edges:
        if adj_a[i] == -1:
            adj_a[i] = j
        else:
            adj_b[i] = j
        if adj_a[j] == -1:
            adj_a[j] = i
        else:
            adj_b[j] = i
    for (i, j) in beta_edges:
        if adj_a[i] == -1:
            adj_a[i] = j
        else:
            adj_b[i] = j
        if adj_a[j] == -1:
            adj_a[j] = i
        else:
            adj_b[j] = i
    # Every vertex must have degree 2.
    for v in range(n):
        if adj_b[v] == -1:
            return False
    prev = -1
    cur = 0
    count = 0
    start = 0
    while True:
        if adj_a[cur] != prev:
            nxt = adj_a[cur]
        else:
            nxt = adj_b[cur]
        prev = cur
        cur = nxt
        count += 1
        if cur == start:
            return count == n
        if count > n:
            return False
