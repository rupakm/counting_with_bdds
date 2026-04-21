"""Compose v3 - per-L-profile crossings ZDD with alpha factorization.

Improvements over compose_v2:

1. Instead of calling `enumerate_crossing_subsets` for every
   (prof_L, prof_U) pair (expensive Python recursion, most empty), we
   build ONE Graphillion ZDD per distinct prof_L with L-side degrees
   fixed and U-side degrees unconstrained. The ZDD is iterated once,
   and each C is bucketed by (prof_U induced, alpha collapsed) on the
   fly.

2. The inner compose loop is (beta_L x beta_U x alpha), not
   (beta_L x beta_U x C); many C's collapse to the same alpha.

3. Per-profile-L work is independent, so this form is
   embarrassingly parallel across profiles.

Validated on 4x4, 5x5, 6x6 against both the monolithic Graphillion
Hamiltonian-cycle oracle and the compose_v1 pair-iteration composer.
"""

from __future__ import annotations

from collections import Counter, defaultdict

from graphillion import GraphSet

from compose import _bucket_by_profile
from compose_v2 import (
    _matching_of_path_structure,
    alpha_of_crossings,
    has_singleton_cycle,
    is_hamiltonian_cycle_on_vmatch,
)
from half_tours import half_tour_structures, split_board


def count_closed_tours_v3(rows: int, cols: int) -> int:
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
    boundary_U_set = set(split.boundary_U)

    GraphSet.set_universe(list(split.crossing))

    total = 0
    for prof_L, items_L in bucket_L.items():
        req_L = dict(zip(b_L_sorted, prof_L))
        # Build the L-constrained crossings ZDD; U-degrees free in {0,1,2}.
        deg: dict[int, object] = dict(req_L)
        for v in b_U_sorted:
            deg[v] = range(3)
        zdd = GraphSet.graphs(degree_constraints=deg, no_loop=True)
        # Tabulate alpha counts by induced prof_U.
        alpha_table: dict[tuple[int, ...], Counter] = defaultdict(Counter)
        for edge_subset in zdd:
            u_deg = [0] * len(b_U_sorted)
            u_idx = {v: i for i, v in enumerate(b_U_sorted)}
            for u, v in edge_subset:
                if u in boundary_U_set:
                    u_deg[u_idx[u]] += 1
                if v in boundary_U_set:
                    u_deg[u_idx[v]] += 1
            prof_U = tuple(u_deg)
            if prof_U not in bucket_U:
                continue
            req_U = dict(zip(b_U_sorted, prof_U))
            req: dict[int, int] = {}
            req.update(req_L)
            req.update(req_U)
            if has_singleton_cycle(edge_subset, req):
                continue
            V_match = frozenset(v for v, r in req.items() if r == 1)
            a = alpha_of_crossings(edge_subset, req, V_match)
            alpha_table[prof_U][(V_match, a)] += 1
        # Now compose. For each prof_U with any alpha entries, iterate
        # bucket entries.
        for prof_U, alpha_counter in alpha_table.items():
            items_U = bucket_U[prof_U]
            for P_L, n_L in items_L:
                beta_L = _matching_of_path_structure(P_L)
                for P_U, n_U in items_U:
                    beta_U = _matching_of_path_structure(P_U)
                    beta = beta_L | beta_U
                    for (V_match, a), c_a in alpha_counter.items():
                        if is_hamiltonian_cycle_on_vmatch(V_match, beta, a):
                            total += n_L * n_U * c_a
    return total
