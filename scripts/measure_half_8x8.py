"""Measure 8x8 half-tour path-structure distribution.

Writes the results to scripts/half_8x8_report.txt:
  * #half-tours (ZDD length)
  * #distinct path structures
  * #profile buckets
  * max bucket size
  * sum-of-squares of bucket sizes (drives pair-iteration cost)
  * profile distribution (head, by bucket size)
"""
from __future__ import annotations

import os
import sys
import time
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from compose import _profile
from half_tours import path_structure, split_board

from graphillion import GraphSet


def main() -> None:
    split = split_board(8, 8)
    GraphSet.set_universe(list(split.L_edges))
    deg = {v: 2 for v in split.interior_L}
    for v in split.boundary_L:
        deg[v] = range(3)

    t0 = time.time()
    zdd = GraphSet.graphs(degree_constraints=deg, no_loop=True)
    build_time = time.time() - t0
    total = zdd.len()

    t0 = time.time()
    counter: Counter = Counter()
    vertices_set = set(split.L_vertices)
    boundary = split.boundary_L
    for i, edge_subset in enumerate(zdd):
        counter[path_structure(vertices_set, edge_subset, boundary)] += 1
        if (i + 1) % 5_000_000 == 0:
            dt = time.time() - t0
            print(
                f"  iterated {i+1:,} / {total:,} "
                f"({(i+1)/total:.0%}) elapsed={dt:.0f}s |distinct|={len(counter):,}",
                flush=True,
            )
    iter_time = time.time() - t0

    b_sorted = tuple(sorted(boundary))
    buckets: dict = defaultdict(int)
    for P, n in counter.items():
        buckets[_profile(P, b_sorted)] += 1

    lines = []
    lines.append(f"build_time={build_time:.2f}s")
    lines.append(f"iter+aggregate_time={iter_time:.2f}s")
    lines.append(f"#half-tours={total:,}")
    lines.append(f"#distinct_path_structures={len(counter):,}")
    lines.append(f"#profile_buckets={len(buckets):,}")
    lines.append(f"max_bucket_size={max(buckets.values()):,}")
    lines.append(f"sum_squared_bucket_sizes={sum(v*v for v in buckets.values()):,}")
    sorted_bs = sorted(buckets.values(), reverse=True)
    lines.append(f"top-20-bucket-sizes={sorted_bs[:20]}")
    out = "\n".join(lines) + "\n"
    print(out, flush=True)
    report = os.path.join(os.path.dirname(__file__), "half_8x8_report.txt")
    with open(report, "w") as f:
        f.write(out)


if __name__ == "__main__":
    main()
