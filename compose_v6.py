"""Compose v6 - bitmask inner loop + per-worker S[pi] cache.

Replaces compose_v5's dict/set-heavy inner loop with:

  1. Bitmask/canonical-index representation of V_match_U and matchings
     thereon. single_cycle checks become array walks with no Python-set
     churn.
  2. Per-prof_U cache of S[pi_path] = sum of n_U over beta_U in the
     bucket such that (pi_path + beta_U) forms a single Hamiltonian
     cycle on V_match_U. Amortizes the beta_U iteration across all
     (prof_L, alpha, beta_L) that hit the same prof_U.
  3. Cap precompute at |V_match_U| <= 12 (k <= 6); fall back to direct
     on-the-fly check for larger (rare on 8x8 in practice).
"""
from __future__ import annotations

import os
from collections import Counter, OrderedDict, defaultdict
from multiprocessing import get_context

from graphillion import GraphSet

from cache_half import get_lower_upper_counters
from checkpoint import load_checkpoint, save_checkpoint
from compose import _bucket_by_profile
from compose_v2 import (
    _matching_of_path_structure,
    alpha_of_crossings,
    has_singleton_cycle,
)
from compose_fast import canonicalize_matching, single_cycle_fast
from compose_v5 import path_structure_of_alpha_betaL
from half_tours import split_board
from reflection import upper_counter_by_reflection  # noqa: F401 - used via cache_half


_BUCKET_L: dict = {}
_BUCKET_U: dict = {}
_B_L_SORTED: tuple = ()
_B_U_SORTED: tuple = ()
_BOUNDARY_U_SET: frozenset = frozenset()
_CROSSINGS: tuple = ()

# Per-worker cache: prof_U -> (V_match_U_vertices_tuple, v_to_i, S_dict_or_None,
# canonical_betas_for_fallback).  S_dict_or_None is None when V_match_U is too
# big to precompute, in which case we fall back to direct iteration.
_PROF_U_CACHE: OrderedDict = OrderedDict()

# Keep per-worker cache bounded to avoid long-run RSS growth.
PROF_U_CACHE_MAX_ENTRIES = int(os.getenv("PROF_U_CACHE_MAX_ENTRIES", "50000"))

# Fallback entries (S_dict is None) carry large beta lists; skip caching by
# default to reduce memory pressure on Linux cluster nodes.
PROF_U_CACHE_CACHE_FALLBACK = os.getenv("PROF_U_CACHE_CACHE_FALLBACK", "0") == "1"

# Threshold: precompute S[pi] only when |V_match_U| <= MAX_PRECOMPUTE_N.
# Number of matchings complementary to a given matching on 2k vertices is
# (k-1)! * 2^(k-1). For k=6 (2k=12) this is 3840; for k=7 it jumps to
# 46080; for k=8 it is 645120.
MAX_PRECOMPUTE_N = 12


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


def _cache_get_prof_u(prof_U: tuple[int, ...]):
    cached = _PROF_U_CACHE.pop(prof_U, None)
    if cached is not None:
        _PROF_U_CACHE[prof_U] = cached  # LRU touch.
    return cached


def _cache_set_prof_u(prof_U: tuple[int, ...], cached) -> None:
    _PROF_U_CACHE[prof_U] = cached
    while len(_PROF_U_CACHE) > PROF_U_CACHE_MAX_ENTRIES:
        _PROF_U_CACHE.popitem(last=False)


def _init_worker_fork() -> None:
    import gc
    gc.disable()
    GraphSet.set_universe(list(_CROSSINGS))


def _enumerate_complementary_matchings(
    n: int,
    beta_edges_idx: tuple[tuple[int, int], ...],
):
    """Enumerate all perfect matchings pi on n vertices {0..n-1} such
    that beta_edges_idx + pi is a single Hamiltonian n-cycle.

    Implemented by walking alternating Ham-cycles starting from vertex
    0. We DFS over possible next β/π edges. Total count =
    (k-1)! * 2^(k-1) where n = 2k.
    """
    # Build β adjacency.
    beta_adj = [-1] * n
    for a, b in beta_edges_idx:
        beta_adj[a] = b
        beta_adj[b] = a
    # We need every vertex to appear in exactly one β edge.
    if any(x == -1 for x in beta_adj):
        return
    # Walk: start at 0. First edge is β -> beta_adj[0]. Then π to some
    # unvisited vertex. Then β. Then π. ...
    # To fix the cycle's rotation + reflection, we fix the first edge to
    # be β (not π), and we fix the starting vertex to be 0.
    # This gives (k-1)! * 2^(k-1) cycles in total.

    # State: current vertex, visited mask, chosen π edges so far.
    # We choose the NEXT π edge at each "odd" position (after a β edge).

    # Vertex 0 -> β to beta_adj[0]. We're now at beta_adj[0], visited={0, beta_adj[0]}.
    # From beta_adj[0], we pick a π edge to some unvisited vertex v.
    # Then β from v to beta_adj[v], visited += {v, beta_adj[v]}.
    # Continue. After (k-1) π-edges chosen, the last vertex (2k-th visited)
    # must loop back to 0 via a closing π-edge.

    start = 0
    first_end = beta_adj[start]
    visited = (1 << start) | (1 << first_end)
    pi_edges: list[tuple[int, int]] = []

    def recurse(cur: int, visited_mask: int):
        # cur is the "last vertex of a β-edge", we need to extend a π-edge from cur.
        nonlocal pi_edges
        remaining = (1 << n) - 1 - visited_mask
        if remaining == 0:
            # All vertices visited. Close the cycle with a π-edge from cur back to start.
            u, v = (cur, start) if cur < start else (start, cur)
            pi_edges.append((u, v))
            yield tuple(sorted(pi_edges))
            pi_edges.pop()
            return
        # Try each unvisited vertex as the π-partner of cur.
        r = remaining
        while r:
            lowbit = r & -r
            nxt = lowbit.bit_length() - 1
            r &= r - 1
            u, v = (cur, nxt) if cur < nxt else (nxt, cur)
            pi_edges.append((u, v))
            end = beta_adj[nxt]
            new_vis = visited_mask | (1 << nxt) | (1 << end)
            yield from recurse(end, new_vis)
            pi_edges.pop()

    yield from recurse(first_end, visited)


def _precompute_S_for_bucket(
    prof_U: tuple[int, ...],
) -> dict:
    """Returns a dict: canonical π (tuple of (i,j) pairs sorted) ->
    sum n_U over β_U in bucket_U[prof_U] such that (π + β_U) is a
    single Ham cycle on V_match_U.
    """
    items_U = _BUCKET_U[prof_U]
    b_U_sorted = _B_U_SORTED
    V_match_U_tuple = tuple(v for i, v in enumerate(b_U_sorted) if prof_U[i] == 1)
    v_to_i = {v: i for i, v in enumerate(V_match_U_tuple)}
    n = len(V_match_U_tuple)
    if n == 0 or n > MAX_PRECOMPUTE_N:
        return None
    S: dict = defaultdict(int)
    for P_U, n_U in items_U:
        beta_U_edges = frozenset(p for p in P_U if len(p) == 2)
        beta_idx = canonicalize_matching(beta_U_edges, v_to_i)
        if len(beta_idx) != n // 2:
            # This β_U doesn't match the expected size (shouldn't happen in
            # well-formed prof_U entries).
            continue
        for pi_canonical in _enumerate_complementary_matchings(n, beta_idx):
            S[pi_canonical] += n_U
    return dict(S)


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
        V_match_U = v_match_u_by_prof[prof_U]
        # Look up or compute S for this prof_U.
        cached = _cache_get_prof_u(prof_U)
        if cached is None:
            S_dict = _precompute_S_for_bucket(prof_U)
            V_match_U_list = tuple(sorted(V_match_U))
            v_to_i = {v: i for i, v in enumerate(V_match_U_list)}
            # Cache the fallback betas if we can't use S.
            fallback_betas = None
            if S_dict is None:
                items_U = bucket_U[prof_U]
                fallback_betas = [
                    (canonicalize_matching(
                        frozenset(p for p in P_U if len(p) == 2), v_to_i
                    ), n_U)
                    for P_U, n_U in items_U
                ]
            cached = (V_match_U_list, v_to_i, S_dict, fallback_betas)
            if S_dict is not None or PROF_U_CACHE_CACHE_FALLBACK:
                _cache_set_prof_u(prof_U, cached)
        V_match_U_list, v_to_i, S_dict, fallback_betas = cached
        n = len(V_match_U_list)
        # Populate W.
        W: dict = defaultdict(int)
        for a, c_a in alphas.items():
            for beta_L, n_L in betas_L:
                has_cycle, pi_path = path_structure_of_alpha_betaL(
                    a, beta_L, V_match_L, V_match_U
                )
                if has_cycle:
                    continue
                pi_canonical = canonicalize_matching(pi_path, v_to_i)
                W[pi_canonical] += c_a * n_L
        if not W:
            continue
        if S_dict is not None:
            for pi_canonical, w in W.items():
                partial += w * S_dict.get(pi_canonical, 0)
        else:
            # Fallback: direct single_cycle check against each canonicalized β_U.
            for pi_canonical, w in W.items():
                tot_u = 0
                for beta_canonical, n_U in fallback_betas:
                    if single_cycle_fast(n, pi_canonical, beta_canonical):
                        tot_u += n_U
                partial += w * tot_u
    return partial


def _work_one_profile_L_keyed(prof_L):
    return prof_L, _work_one_profile_L(prof_L)


def count_closed_tours_v6(
    rows: int,
    cols: int,
    n_workers: int | None = None,
    start_method: str = "fork",
    verbose: bool = False,
    checkpoint_path: str | None = None,
    checkpoint_every_sec: float = 60.0,
) -> int:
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
        print(f"  buckets: L={len(bucket_L):,}  U={len(bucket_U):,}", flush=True)
    del lower, upper

    b_L_sorted = tuple(sorted(split.boundary_L))
    b_U_sorted = tuple(sorted(split.boundary_U))
    boundary_U_set = frozenset(split.boundary_U)
    crossings = tuple(split.crossing)
    if n_workers is None:
        n_workers = os.cpu_count() or 1

    _set_shared_state(
        bucket_L, bucket_U, b_L_sorted, b_U_sorted, boundary_U_set, crossings
    )

    all_tasks = list(bucket_L.keys())
    meta = {"rows": rows, "cols": cols, "method": "v6", "n_tasks": len(all_tasks)}

    done: set = set()
    total = 0
    if checkpoint_path is not None:
        prior = load_checkpoint(checkpoint_path)
        if prior is not None:
            if prior.meta.get("rows") != rows or prior.meta.get("cols") != cols:
                raise ValueError(
                    f"checkpoint {checkpoint_path} is for a different board "
                    f"({prior.meta!r}), refusing to resume"
                )
            done = set(prior.done)
            total = prior.partial
            if verbose:
                print(
                    f"  resuming from checkpoint: done={len(done):,}/"
                    f"{len(all_tasks):,} partial={total:,}",
                    flush=True,
                )
    tasks = [t for t in all_tasks if t not in done]
    if verbose:
        print(
            f"  compose over {len(tasks):,} prof_L tasks "
            f"(of {len(all_tasks):,}), workers={n_workers}",
            flush=True,
        )
    if not tasks:
        return total

    t0 = time.time()
    last_ckpt = time.time()

    def _maybe_checkpoint(force: bool = False) -> None:
        nonlocal last_ckpt
        if checkpoint_path is None:
            return
        now = time.time()
        if force or now - last_ckpt >= checkpoint_every_sec:
            save_checkpoint(checkpoint_path, done, total, meta)
            last_ckpt = now

    if n_workers <= 1:
        GraphSet.set_universe(list(crossings))
        report_every = max(1, len(tasks) // 200)
        for i, t in enumerate(tasks):
            total += _work_one_profile_L(t)
            done.add(t)
            _maybe_checkpoint()
            if verbose and ((i + 1) % report_every == 0):
                dt = time.time() - t0
                frac = (i + 1) / len(tasks)
                eta = dt / frac - dt
                print(
                    f"    [{i+1:,}/{len(tasks):,}] ({frac:.1%}) elapsed={dt:.0f}s eta={eta:.0f}s partial={total:,}",
                    flush=True,
                )
        _maybe_checkpoint(force=True)
        return total

    ctx = get_context(start_method)
    chunk = max(1, min(64, len(tasks) // (n_workers * 256)))
    if verbose:
        print(f"    pool.imap_unordered chunksize={chunk}", flush=True)
    with ctx.Pool(processes=n_workers, initializer=_init_worker_fork) as pool:
        n_done_this_run = 0
        report_every = max(1, len(tasks) // 200)
        last_report = time.time()
        for prof_L, partial in pool.imap_unordered(
            _work_one_profile_L_keyed, tasks, chunksize=chunk
        ):
            total += partial
            done.add(prof_L)
            n_done_this_run += 1
            _maybe_checkpoint()
            if verbose and (
                n_done_this_run % report_every == 0
                or time.time() - last_report > 60
            ):
                last_report = time.time()
                dt = time.time() - t0
                frac = n_done_this_run / len(tasks)
                eta = dt / frac - dt
                print(
                    f"    [{n_done_this_run:,}/{len(tasks):,}] ({frac:.1%}) elapsed={dt:.0f}s eta={eta:.0f}s partial={total:,}",
                    flush=True,
                )
    _maybe_checkpoint(force=True)
    return total
