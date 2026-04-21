"""Alpha-factored composer.

See DESIGN_8x8.md for the algebra. Summary:

For each profile pair (prof_L, prof_U), each valid crossing subset C has
a canonical "collapsed" matching alpha(C) on V_match (= req=1 boundary
vertices). We tabulate count of C's per alpha and per profile-pair; the
inner-loop compose becomes

    total = sum_{prof_L, prof_U, alpha}
              c_alpha[prof_L, prof_U, alpha]
              * sum_{beta_L in bucket_L[prof_L]} sum_{beta_U in bucket_U[prof_U]}
                  h_L(prof_L, beta_L) * h_U(prof_U, beta_U)
                  * [beta_L union beta_U union alpha = single cycle on V_match].

Compared with the pair-iteration composer, alpha tabulation compresses the
inner loop over C into an inner loop over alpha whenever many C's induce
the same collapsed matching.
"""

from __future__ import annotations

from collections import Counter

from compose import (
    _bucket_by_profile,
    enumerate_crossing_subsets,
)
from half_tours import half_tour_structures, split_board


def alpha_of_crossings(
    C: list[tuple[int, int]] | tuple[tuple[int, int], ...],
    req: dict[int, int],
    V_match: set[int] | frozenset[int],
) -> frozenset[tuple[int, int]]:
    """Collapse each C-path to a single edge between its two V_match endpoints.

    Preconditions: C has no pure-singleton cycle (call `has_singleton_cycle`
    first if unsure). Each req=1 vertex touched by C has deg_C = 1; each
    req=2 vertex has deg_C = 2.
    """
    adj: dict[int, list[int]] = {}
    for u, v in C:
        adj.setdefault(u, []).append(v)
        adj.setdefault(v, []).append(u)
    pairs: list[tuple[int, int]] = []
    visited: set[int] = set()
    for start in list(V_match):
        if start in visited or start not in adj:
            continue
        # Walk until we hit another V_match vertex.
        prev = None
        cur = start
        while True:
            visited.add(cur)
            nbrs = adj.get(cur, [])
            # Pick next neighbor (not prev).
            nxt = None
            for n in nbrs:
                if n != prev:
                    nxt = n
                    break
                # Multi-edge guard (doesn't apply to simple bipartite crossings)
            if nxt is None:
                break
            prev = cur
            cur = nxt
            if cur in V_match:
                visited.add(cur)
                a, b = sorted((start, cur))
                pairs.append((a, b))
                break
    return frozenset(pairs)


def has_singleton_cycle(
    C: list[tuple[int, int]] | tuple[tuple[int, int], ...],
    req: dict[int, int],
) -> bool:
    """True if C contains a connected component (cycle) consisting entirely
    of req=2 vertices. Such a cycle cannot be incorporated into the closing
    Hamiltonian cycle, so the composition is invalid.
    """
    adj: dict[int, list[int]] = {}
    for u, v in C:
        adj.setdefault(u, []).append(v)
        adj.setdefault(v, []).append(u)
    visited: set[int] = set()
    for start in adj:
        if start in visited:
            continue
        # BFS component, track if every vertex has deg 2 (=> cycle).
        comp = [start]
        stack = [start]
        visited.add(start)
        while stack:
            x = stack.pop()
            for y in adj[x]:
                if y not in visited:
                    visited.add(y)
                    comp.append(y)
                    stack.append(y)
        # In any component made entirely of req=2 vertices, deg must be 2
        # at every vertex (each req=2 has deg 2 in C by profile def).
        if all(req.get(v, 0) == 2 for v in comp):
            # This component is a cycle through singletons only.
            return True
    return False


def is_hamiltonian_cycle_on_vmatch(
    V_match: set[int] | frozenset[int],
    beta: frozenset[tuple[int, int]],
    alpha: frozenset[tuple[int, int]],
) -> bool:
    """Check: does (beta + alpha) form a single 2-regular connected
    multigraph covering V_match exactly?
    """
    if not V_match:
        return False
    deg: dict[int, int] = {v: 0 for v in V_match}
    adj: dict[int, list[int]] = {v: [] for v in V_match}
    for u, v in list(beta) + list(alpha):
        if u not in deg or v not in deg:
            return False
        deg[u] += 1
        deg[v] += 1
        adj[u].append(v)
        adj[v].append(u)
    if any(d != 2 for d in deg.values()):
        return False
    # Connectivity check (ignoring multiplicity; multiedges form a 2-cycle
    # which is a valid component of length 2; we require exactly one
    # component).
    start = next(iter(V_match))
    seen = {start}
    stack = [start]
    while stack:
        x = stack.pop()
        for y in adj[x]:
            if y not in seen:
                seen.add(y)
                stack.append(y)
    return seen == set(V_match)


def _matching_of_path_structure(
    P: frozenset[tuple[int, ...]],
) -> frozenset[tuple[int, int]]:
    """Extract the non-trivial-pair matching from a path structure."""
    return frozenset(pair for pair in P if len(pair) == 2)


def count_closed_tours_alpha(rows: int, cols: int) -> int:
    split = split_board(rows, cols)
    lower = half_tour_structures(
        split.L_vertices, split.L_edges, split.interior_L, split.boundary_L
    )
    upper = half_tour_structures(
        split.U_vertices, split.U_edges, split.interior_U, split.boundary_U
    )
    bucket_L = _bucket_by_profile(lower, split.boundary_L)
    bucket_U = _bucket_by_profile(upper, split.boundary_U)

    b_L_sorted = tuple(sorted(split.boundary_L))
    b_U_sorted = tuple(sorted(split.boundary_U))
    crossings = list(split.crossing)
    total = 0

    for prof_L, items_L in bucket_L.items():
        req_L = dict(zip(b_L_sorted, prof_L))
        sum_L = sum(prof_L)
        for prof_U, items_U in bucket_U.items():
            if sum(prof_U) != sum_L:
                continue
            req_U = dict(zip(b_U_sorted, prof_U))
            Cs = enumerate_crossing_subsets(
                crossings, req_L, req_U, split.boundary_L, split.boundary_U
            )
            if not Cs:
                continue
            req: dict[int, int] = {}
            req.update(req_L)
            req.update(req_U)
            V_match = frozenset(v for v, r in req.items() if r == 1)
            alpha_counts: Counter = Counter()
            for C in Cs:
                if has_singleton_cycle(C, req):
                    continue
                a = alpha_of_crossings(C, req, V_match)
                alpha_counts[a] += 1
            if not alpha_counts:
                continue
            for P_L, n_L in items_L:
                beta_L = _matching_of_path_structure(P_L)
                for P_U, n_U in items_U:
                    beta_U = _matching_of_path_structure(P_U)
                    beta = beta_L | beta_U
                    for alpha, c_alpha in alpha_counts.items():
                        if is_hamiltonian_cycle_on_vmatch(V_match, beta, alpha):
                            total += n_L * n_U * c_alpha
    return total
