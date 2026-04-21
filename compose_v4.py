"""Compose v4 - v3 plus horizontal-reflection symmetry.

For even-row boards, the upper half's path-structure counter is obtained
by reflecting the lower half's counter. This halves aggregation cost
(relevant for 8x8, where each half takes ~25 min to iterate in pure
Python). The compose algorithm itself is unchanged from v3_parallel.
"""
from __future__ import annotations

import os
from collections import Counter, defaultdict
from multiprocessing import Pool

from graphillion import GraphSet

from compose import _bucket_by_profile
from compose_v2 import (
    _matching_of_path_structure,
    alpha_of_crossings,
    has_singleton_cycle,
    is_hamiltonian_cycle_on_vmatch,
)
from half_tours import half_tour_structures, split_board
from reflection import upper_counter_by_reflection


_WORKER_STATE: dict = {}


def _init_worker(
    crossings: list,
    b_L_sorted: tuple,
    b_U_sorted: tuple,
    boundary_U_set: set,
    bucket_U: dict,
) -> None:
    GraphSet.set_universe(list(crossings))
    _WORKER_STATE["b_L_sorted"] = b_L_sorted
    _WORKER_STATE["b_U_sorted"] = b_U_sorted
    _WORKER_STATE["boundary_U_set"] = boundary_U_set
    _WORKER_STATE["bucket_U"] = bucket_U


def _work_one_profile_L(args: tuple) -> int:
    prof_L, items_L = args
    b_L_sorted = _WORKER_STATE["b_L_sorted"]
    b_U_sorted = _WORKER_STATE["b_U_sorted"]
    boundary_U_set = _WORKER_STATE["boundary_U_set"]
    bucket_U = _WORKER_STATE["bucket_U"]

    req_L = dict(zip(b_L_sorted, prof_L))
    deg: dict[int, object] = dict(req_L)
    for v in b_U_sorted:
        deg[v] = range(3)
    zdd = GraphSet.graphs(degree_constraints=deg, no_loop=True)

    u_idx = {v: i for i, v in enumerate(b_U_sorted)}
    alpha_table: dict = defaultdict(Counter)
    for edge_subset in zdd:
        u_deg = [0] * len(b_U_sorted)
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

    partial = 0
    for prof_U, alpha_counter in alpha_table.items():
        items_U = bucket_U[prof_U]
        for P_L, n_L in items_L:
            beta_L = _matching_of_path_structure(P_L)
            for P_U, n_U in items_U:
                beta_U = _matching_of_path_structure(P_U)
                beta = beta_L | beta_U
                for (V_match, a), c_a in alpha_counter.items():
                    if is_hamiltonian_cycle_on_vmatch(V_match, beta, a):
                        partial += n_L * n_U * c_a
    return partial


def _compute_lower_and_upper(rows: int, cols: int):
    split = split_board(rows, cols)
    lower = half_tour_structures(
        split.L_vertices, split.L_edges, split.interior_L, split.boundary_L
    )
    if rows % 2 == 0:
        upper = upper_counter_by_reflection(lower, rows, cols)
    else:
        upper = half_tour_structures(
            split.U_vertices, split.U_edges, split.interior_U, split.boundary_U
        )
    return split, lower, upper


def count_closed_tours_v4(
    rows: int,
    cols: int,
    n_workers: int | None = None,
) -> int:
    split, lower, upper = _compute_lower_and_upper(rows, cols)
    bucket_L = _bucket_by_profile(lower, split.boundary_L)
    bucket_U = _bucket_by_profile(upper, split.boundary_U)

    b_L_sorted = tuple(sorted(split.boundary_L))
    b_U_sorted = tuple(sorted(split.boundary_U))
    boundary_U_set = set(split.boundary_U)
    crossings = list(split.crossing)
    if n_workers is None:
        n_workers = os.cpu_count() or 1

    tasks = list(bucket_L.items())
    if n_workers <= 1:
        _init_worker(crossings, b_L_sorted, b_U_sorted, boundary_U_set, bucket_U)
        return sum(_work_one_profile_L(t) for t in tasks)
    with Pool(
        processes=n_workers,
        initializer=_init_worker,
        initargs=(crossings, b_L_sorted, b_U_sorted, boundary_U_set, bucket_U),
    ) as pool:
        partials = pool.map(_work_one_profile_L, tasks, chunksize=16)
    return sum(partials)
