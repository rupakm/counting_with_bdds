"""Compose v5 - pi_path factorization + fork-based shared state.

Key speedup over v4: for fixed (prof_L, prof_U, alpha), the contribution
of (beta_L, beta_U) depends only on the matching pi_path on V_match_U
induced by walking (alpha + beta_L). Different beta_L's sharing the
same pi_path can be aggregated before iterating beta_U.

Algorithm per (prof_L, prof_U):
  for each (alpha, c_alpha) in alpha_table[prof_U]:
      W[pi_path] accumulated as c_alpha * n_L when (alpha+beta_L) is
        cycle-free with that pi_path.
  for each (P_U, n_U) in items_U:
      for each (pi_path, w) in W:
          if (pi_path + beta_U) is a single cycle on V_match_U:
              partial += w * n_U

Cost: |alpha_table| * |items_L| + |items_U| * |distinct pi_path|,
vs v4's |alpha_table| * |items_L| * |items_U|.

Memory: for 8x8 the counters are large (~1 GB pickled). We keep
bucket_L/bucket_U in module globals and rely on multiprocessing fork
(copy-on-write) so workers share the parent's memory without pickling.
"""
from __future__ import annotations

import os
from collections import Counter, defaultdict
from multiprocessing import Pool, get_context

from graphillion import GraphSet

from cache_half import get_lower_upper_counters
from compose import _bucket_by_profile
from compose_v2 import (
    _matching_of_path_structure,
    alpha_of_crossings,
    has_singleton_cycle,
)
from half_tours import split_board


# Module-level state shared with workers via fork / copy-on-write.
_BUCKET_L: dict = {}
_BUCKET_U: dict = {}
_B_L_SORTED: tuple = ()
_B_U_SORTED: tuple = ()
_BOUNDARY_U_SET: frozenset = frozenset()
_CROSSINGS: tuple = ()


def _set_shared_state(
    bucket_L: dict,
    bucket_U: dict,
    b_L_sorted: tuple,
    b_U_sorted: tuple,
    boundary_U_set: frozenset,
    crossings: tuple,
) -> None:
    global _BUCKET_L, _BUCKET_U, _B_L_SORTED, _B_U_SORTED, _BOUNDARY_U_SET, _CROSSINGS
    _BUCKET_L = bucket_L
    _BUCKET_U = bucket_U
    _B_L_SORTED = b_L_sorted
    _B_U_SORTED = b_U_sorted
    _BOUNDARY_U_SET = boundary_U_set
    _CROSSINGS = crossings


def _uf_components(
    vertices: set[int] | frozenset[int],
    edges: list[tuple[int, int]],
) -> dict[int, list[int]]:
    parent = {v: v for v in vertices}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for u, v in edges:
        ru, rv = find(u), find(v)
        if ru != rv:
            parent[ru] = rv
    comps: dict[int, list[int]] = defaultdict(list)
    for v in vertices:
        comps[find(v)].append(v)
    return comps


def path_structure_of_alpha_betaL(
    alpha: frozenset[tuple[int, int]],
    beta_L: frozenset[tuple[int, int]],
    V_match_L: frozenset[int],
    V_match_U: frozenset[int],
) -> tuple[bool, frozenset[tuple[int, int]]]:
    """Components of (alpha + beta_L) on V_match. In a valid config each
    is either (a) a path whose two endpoints are in V_match_U, or (b) a
    cycle entirely inside V_match_L. Returns (has_cycle, pi_path).
    """
    V_match = V_match_L | V_match_U
    edges = list(alpha) + list(beta_L)
    comps = _uf_components(V_match, edges)
    pi_path: list[tuple[int, int]] = []
    for members in comps.values():
        u_ends = [v for v in members if v in V_match_U]
        if len(u_ends) == 0:
            return True, frozenset()
        if len(u_ends) == 2:
            pi_path.append(tuple(sorted(u_ends)))
        else:
            return True, frozenset()
    return False, frozenset(pi_path)


def single_cycle_on_vmatch_u(
    V_match_U: frozenset[int],
    pi_path: frozenset[tuple[int, int]],
    beta_U: frozenset[tuple[int, int]],
) -> bool:
    if not V_match_U:
        return False
    n = len(V_match_U)
    if len(pi_path) != n // 2 or len(beta_U) != n // 2:
        return False
    adj: dict[int, list[int]] = {v: [] for v in V_match_U}
    for u, v in list(pi_path) + list(beta_U):
        if u not in adj or v not in adj:
            return False
        adj[u].append(v)
        adj[v].append(u)
    if any(len(adj[v]) != 2 for v in V_match_U):
        return False
    start = next(iter(V_match_U))
    seen = {start}
    stack = [start]
    while stack:
        x = stack.pop()
        for y in adj[x]:
            if y not in seen:
                seen.add(y)
                stack.append(y)
    return seen == set(V_match_U)


def _init_worker_fork() -> None:
    """In fork mode, workers inherit all module globals. We only need to
    re-initialize Graphillion's universe per-process. We also disable the
    cyclic GC in the worker - the workload creates many short-lived set/
    dict objects and the generational collector burns measurable time.
    """
    import gc
    gc.disable()
    GraphSet.set_universe(list(_CROSSINGS))


def _work_one_profile_L(prof_L: tuple[int, ...]) -> int:
    items_L = _BUCKET_L[prof_L]
    b_L_sorted = _B_L_SORTED
    b_U_sorted = _B_U_SORTED
    boundary_U_set = _BOUNDARY_U_SET
    bucket_U = _BUCKET_U

    req_L = dict(zip(b_L_sorted, prof_L))
    V_match_L = frozenset(v for v in b_L_sorted if req_L[v] == 1)
    deg: dict[int, object] = dict(req_L)
    for v in b_U_sorted:
        deg[v] = range(3)
    zdd = GraphSet.graphs(degree_constraints=deg, no_loop=True)

    u_idx = {v: i for i, v in enumerate(b_U_sorted)}
    # alpha_table[prof_U] = Counter of alpha matchings (each with its # of C's).
    # V_match_U is determined by prof_U and cached alongside.
    alpha_table: dict = defaultdict(Counter)
    v_match_u_by_prof: dict = {}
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
        if prof_U not in v_match_u_by_prof:
            v_match_u_by_prof[prof_U] = frozenset(
                v for i, v in enumerate(b_U_sorted) if prof_U[i] == 1
            )
        V_match_U = v_match_u_by_prof[prof_U]
        req_U = dict(zip(b_U_sorted, prof_U))
        req: dict[int, int] = {}
        req.update(req_L)
        req.update(req_U)
        if has_singleton_cycle(edge_subset, req):
            continue
        a = alpha_of_crossings(edge_subset, req, V_match_L | V_match_U)
        alpha_table[prof_U][a] += 1

    partial = 0
    betas_L = [(_matching_of_path_structure(P_L), n_L) for P_L, n_L in items_L]
    for prof_U, alphas in alpha_table.items():
        items_U = bucket_U[prof_U]
        V_match_U = v_match_u_by_prof[prof_U]
        betas_U = [(_matching_of_path_structure(P_U), n_U) for P_U, n_U in items_U]
        W: dict = defaultdict(int)
        for a, c_a in alphas.items():
            for beta_L, n_L in betas_L:
                has_cycle, pi_path = path_structure_of_alpha_betaL(
                    a, beta_L, V_match_L, V_match_U
                )
                if has_cycle:
                    continue
                W[pi_path] += c_a * n_L
        if not W:
            continue
        for beta_U, n_U in betas_U:
            for pi_path, w in W.items():
                if single_cycle_on_vmatch_u(V_match_U, pi_path, beta_U):
                    partial += w * n_U
    return partial


def count_closed_tours_v5(
    rows: int,
    cols: int,
    n_workers: int | None = None,
    start_method: str = "fork",
    verbose: bool = False,
) -> int:
    import sys
    import time
    split = split_board(rows, cols)
    t0 = time.time()
    lower, upper = get_lower_upper_counters(rows, cols)
    if verbose:
        print(
            f"  half counters ready in {time.time()-t0:.1f}s  "
            f"|lower|={len(lower):,} |upper|={len(upper):,}",
            flush=True,
        )
    bucket_L = _bucket_by_profile(lower, split.boundary_L)
    bucket_U = _bucket_by_profile(upper, split.boundary_U)
    if verbose:
        print(
            f"  buckets: L={len(bucket_L):,}  U={len(bucket_U):,}",
            flush=True,
        )
    del lower, upper  # free memory; we only need the buckets now.

    b_L_sorted = tuple(sorted(split.boundary_L))
    b_U_sorted = tuple(sorted(split.boundary_U))
    boundary_U_set = frozenset(split.boundary_U)
    crossings = tuple(split.crossing)
    if n_workers is None:
        n_workers = os.cpu_count() or 1

    _set_shared_state(
        bucket_L, bucket_U, b_L_sorted, b_U_sorted, boundary_U_set, crossings
    )

    # Mix task order so workers see a blend of fast and slow profiles
    # from the start. Sorting descending blocks progress reports for
    # 5-10 min while workers chew the 8 slowest profiles simultaneously;
    # sorting ascending keeps a long slow tail. Un-sorted (dict iteration
    # order) gives a natural mix.
    tasks = list(bucket_L.keys())
    if verbose:
        print(f"  compose over {len(tasks):,} prof_L tasks, workers={n_workers}", flush=True)
    t0 = time.time()
    if n_workers <= 1:
        GraphSet.set_universe(list(crossings))
        total = 0
        for i, t in enumerate(tasks):
            total += _work_one_profile_L(t)
            if verbose and (i + 1) % 1000 == 0:
                dt = time.time() - t0
                frac = (i + 1) / len(tasks)
                eta = dt / frac - dt
                print(
                    f"    [{i+1:,}/{len(tasks):,}] ({frac:.1%}) elapsed={dt:.0f}s eta={eta:.0f}s partial={total:,}",
                    flush=True,
                )
        return total

    ctx = get_context(start_method)
    # Smaller chunksize so progress arrives steadily. Each task is
    # microseconds to tens of seconds; chunksize=32 keeps IPC low
    # without hoarding work in large batches.
    chunk = max(1, min(64, len(tasks) // (n_workers * 256)))
    if verbose:
        print(f"    pool.imap_unordered chunksize={chunk}", flush=True)
    with ctx.Pool(processes=n_workers, initializer=_init_worker_fork) as pool:
        total = 0
        done = 0
        report_every = max(1, len(tasks) // 200)
        last_report = time.time()
        for partial in pool.imap_unordered(
            _work_one_profile_L, tasks, chunksize=chunk
        ):
            total += partial
            done += 1
            if verbose and (done % report_every == 0 or time.time() - last_report > 60):
                last_report = time.time()
                dt = time.time() - t0
                frac = done / len(tasks)
                eta = dt / frac - dt
                print(
                    f"    [{done:,}/{len(tasks):,}] ({frac:.1%}) elapsed={dt:.0f}s eta={eta:.0f}s partial={total:,}",
                    flush=True,
                )
    return total
