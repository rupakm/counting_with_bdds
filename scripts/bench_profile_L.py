"""Benchmark single-profile_L work time on 8x8."""
from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from compose import _bucket_by_profile
from compose_v5 import (
    _init_worker_fork,
    _set_shared_state,
    _work_one_profile_L,
)
from cache_half import get_lower_upper_counters
from half_tours import split_board


def main() -> None:
    t0 = time.time()
    lower, upper = get_lower_upper_counters(8, 8)
    print(f"counters ready in {time.time()-t0:.1f}s", flush=True)
    split = split_board(8, 8)
    bucket_L = _bucket_by_profile(lower, split.boundary_L)
    bucket_U = _bucket_by_profile(upper, split.boundary_U)
    del lower, upper
    print(f"bucket_L={len(bucket_L):,} bucket_U={len(bucket_U):,}", flush=True)

    # Pick 200 random-ish profile_L's by bucket size: some small, some large.
    sorted_profs = sorted(bucket_L.items(), key=lambda kv: len(kv[1]))
    n = len(sorted_profs)
    # 50 smallest, 50 median, 100 largest
    picks = (
        sorted_profs[:50]
        + sorted_profs[n // 2 - 25:n // 2 + 25]
        + sorted_profs[-100:]
    )
    print(f"benchmarking {len(picks)} profiles", flush=True)

    b_L_sorted = tuple(sorted(split.boundary_L))
    b_U_sorted = tuple(sorted(split.boundary_U))
    boundary_U_set = frozenset(split.boundary_U)
    crossings = tuple(split.crossing)
    _set_shared_state(
        bucket_L, bucket_U, b_L_sorted, b_U_sorted, boundary_U_set, crossings
    )
    _init_worker_fork()

    times = []
    partial_sum = 0
    t_start = time.time()
    for i, (prof_L, items_L) in enumerate(picks):
        t0 = time.time()
        p = _work_one_profile_L(prof_L)
        dt = time.time() - t0
        times.append((len(items_L), dt, p))
        partial_sum += p
        if (i + 1) % 20 == 0:
            elapsed = time.time() - t_start
            print(
                f"  [{i+1}/{len(picks)}] elapsed={elapsed:.1f}s partial={partial_sum:,} "
                f"avg/task={elapsed/(i+1)*1000:.1f}ms",
                flush=True,
            )
    print(f"\nby bucket size:")
    # Sort by bucket size.
    times_sorted = sorted(times, key=lambda x: x[0])
    for b_size, dt, p in times_sorted:
        print(f"  bucket_size={b_size:5d}  dt={dt*1000:7.1f}ms  partial={p}")


if __name__ == "__main__":
    main()
