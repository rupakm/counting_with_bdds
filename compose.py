"""Compose two half-tour counters + crossing edges into a total tour count.

Strategy (following McKay, 1997):

  * `half_tour_structures` gives us Counter[P -> n_P] on each half, where
    P is a path structure = set of endpoint pairs (including singleton
    trivial paths).

  * For any pair (P_L, P_U) and any subset C of crossing edges, the
    multigraph M on the boundary vertices is the union of
      - one "super-edge" per non-trivial path in P_L and P_U, joining
        its two endpoints,
      - the crossing edges C.
    A closed knight's tour corresponds 1:1 to a triple (P_L, P_U, C)
    such that M is a single simple cycle (covering exactly the boundary
    vertices that appear as path endpoints or are crossing-incident).

Naive pair iteration is quadratic in the number of path structures,
which is fine up through 6x6 but blows up at 8x8 (McKay's count is
~7.9M structures per half, so ~6*10^13 pairs). We factor by the
*crossing-degree profile* of each path structure (the per-boundary-
vertex count of required crossings: 0 = interior, 1 = endpoint of a
non-trivial path, 2 = trivial path). Every compatible profile pair
shares the same crossing-edge enumeration, so we pay that cost once
per profile pair rather than once per structure pair.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from half_tours import half_tour_structures, split_board


def required_crossing_degrees(
    structure: frozenset[tuple[int, ...]],
    boundary: set[int] | frozenset[int],
) -> dict[int, int]:
    """For each boundary vertex, the required number of crossing edges:
    2 for a trivial path at v, 1 for a non-trivial-path endpoint at v,
    0 if v is interior of a half-path (absent from the structure).
    """
    req = {v: 0 for v in boundary}
    for pair in structure:
        if len(pair) == 1:
            req[pair[0]] += 2
        else:
            for v in pair:
                req[v] += 1
    return req


def _profile(
    structure: frozenset[tuple[int, ...]],
    boundary_sorted: tuple[int, ...],
) -> tuple[int, ...]:
    req = required_crossing_degrees(structure, set(boundary_sorted))
    return tuple(req[v] for v in boundary_sorted)


def _super_edges(structure: frozenset[tuple[int, ...]]) -> list[tuple[int, int]]:
    return [pair for pair in structure if len(pair) == 2]


def _is_single_cycle(edges: list[tuple[int, int]], active: set[int]) -> bool:
    if not active:
        return False
    # A simple cycle on k vertices has exactly k edges; this invariant
    # also rules out any hypothetical parallel super-edges.
    if len(edges) != len(active):
        return False
    adj: dict[int, list[int]] = {v: [] for v in active}
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    if not all(len(adj[v]) == 2 for v in active):
        return False
    start = next(iter(active))
    visited = {start}
    stack = [start]
    while stack:
        x = stack.pop()
        for y in adj[x]:
            if y not in visited:
                visited.add(y)
                stack.append(y)
    return visited == active


def enumerate_crossing_subsets(
    crossings: list[tuple[int, int]] | tuple[tuple[int, int], ...],
    profile_L: dict[int, int],
    profile_U: dict[int, int],
    boundary_L: set[int] | frozenset[int],
    boundary_U: set[int] | frozenset[int],
) -> list[list[tuple[int, int]]]:
    """All subsets C of `crossings` whose degree profile matches
    `profile_L` on boundary_L and `profile_U` on boundary_U.

    Each crossing is normalised to (l, u) with l in boundary_L and u in
    boundary_U.
    """
    cross_norm: list[tuple[int, int]] = []
    for u, v in crossings:
        if u in boundary_L and v in boundary_U:
            cross_norm.append((u, v))
        elif v in boundary_L and u in boundary_U:
            cross_norm.append((v, u))
        else:
            raise ValueError(f"edge {(u, v)} does not straddle L/U")

    remaining_L = dict(profile_L)
    remaining_U = dict(profile_U)
    # How many remaining crossings touch each vertex (for pruning)?
    reach_L_suffix: list[dict[int, int]] = [{} for _ in range(len(cross_norm) + 1)]
    reach_U_suffix: list[dict[int, int]] = [{} for _ in range(len(cross_norm) + 1)]
    for i in range(len(cross_norm) - 1, -1, -1):
        rL = dict(reach_L_suffix[i + 1])
        rU = dict(reach_U_suffix[i + 1])
        l, u = cross_norm[i]
        rL[l] = rL.get(l, 0) + 1
        rU[u] = rU.get(u, 0) + 1
        reach_L_suffix[i] = rL
        reach_U_suffix[i] = rU

    result: list[list[tuple[int, int]]] = []
    chosen: list[tuple[int, int]] = []

    def recurse(idx: int) -> None:
        if idx == len(cross_norm):
            if all(r == 0 for r in remaining_L.values()) and all(
                r == 0 for r in remaining_U.values()
            ):
                result.append(list(chosen))
            return
        # Pruning: every vertex's remaining requirement must be within
        # the crossings still ahead of us.
        rem_L_suffix = reach_L_suffix[idx]
        rem_U_suffix = reach_U_suffix[idx]
        for v, r in remaining_L.items():
            if r > rem_L_suffix.get(v, 0):
                return
        for v, r in remaining_U.items():
            if r > rem_U_suffix.get(v, 0):
                return
        l, u = cross_norm[idx]
        recurse(idx + 1)
        if remaining_L[l] > 0 and remaining_U[u] > 0:
            remaining_L[l] -= 1
            remaining_U[u] -= 1
            chosen.append((l, u))
            recurse(idx + 1)
            chosen.pop()
            remaining_L[l] += 1
            remaining_U[u] += 1

    recurse(0)
    return result


def count_crossings_forming_single_cycle(
    P_L: frozenset[tuple[int, ...]],
    P_U: frozenset[tuple[int, ...]],
    crossings: list[tuple[int, int]] | tuple[tuple[int, int], ...],
    boundary_L: set[int] | frozenset[int],
    boundary_U: set[int] | frozenset[int],
) -> int:
    """Count crossing-edge subsets that complete (P_L, P_U) into one
    single cycle. Kept as the small-board unit test entry point.
    """
    req_L = required_crossing_degrees(P_L, boundary_L)
    req_U = required_crossing_degrees(P_U, boundary_U)
    if sum(req_L.values()) != sum(req_U.values()):
        return 0
    Cs = enumerate_crossing_subsets(
        crossings, req_L, req_U, boundary_L, boundary_U
    )
    if not Cs:
        return 0
    super_edges = _super_edges(P_L) + _super_edges(P_U)
    active = {v for d in (req_L, req_U) for v, r in d.items() if r > 0}
    count = 0
    for C in Cs:
        if _is_single_cycle(super_edges + C, active):
            count += 1
    return count


def _bucket_by_profile(
    counter: Counter,
    boundary: set[int] | frozenset[int],
) -> dict[tuple[int, ...], list[tuple[frozenset, int]]]:
    boundary_sorted = tuple(sorted(boundary))
    result: dict[tuple[int, ...], list[tuple[frozenset, int]]] = defaultdict(list)
    for P, n in counter.items():
        result[_profile(P, boundary_sorted)].append((P, n))
    return result


def count_closed_tours_decomposed(rows: int, cols: int) -> int:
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

    for profile_L, items_L in bucket_L.items():
        req_L = dict(zip(b_L_sorted, profile_L))
        sum_L = sum(profile_L)
        for profile_U, items_U in bucket_U.items():
            if sum(profile_U) != sum_L:
                continue
            req_U = dict(zip(b_U_sorted, profile_U))
            Cs = enumerate_crossing_subsets(
                crossings, req_L, req_U, split.boundary_L, split.boundary_U
            )
            if not Cs:
                continue
            active = {v for d in (req_L, req_U) for v, r in d.items() if r > 0}
            for P_L, n_L in items_L:
                super_L = _super_edges(P_L)
                for P_U, n_U in items_U:
                    super_U = _super_edges(P_U)
                    super_edges = super_L + super_U
                    for C in Cs:
                        if _is_single_cycle(super_edges + C, active):
                            total += n_L * n_U
    return total
