"""Run the 8x8 closed knight's tour count end-to-end.

Uses the cached lower Counter (computed and pickled the first time
get_lower_counter(8, 8) is invoked, ~25 min) and composes via v5 with
pi_path factorization. Target: 13,267,364,410,532.
"""
from __future__ import annotations

import argparse
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

EXPECTED_8x8 = 13_267_364_410_532


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=8)
    parser.add_argument("--cols", type=int, default=8)
    parser.add_argument("--workers", type=int, default=None)
    parser.add_argument("--method", choices=["v4", "v5", "v6"], default="v6")
    parser.add_argument(
        "--start-method",
        choices=["fork", "spawn", "forkserver"],
        default="fork",
        help="multiprocessing start method (fork saves memory via "
        "copy-on-write, at the cost of some library compatibility)",
    )
    args = parser.parse_args()

    try:
        mp.set_start_method(args.start_method, force=True)
    except RuntimeError:
        pass

    print(
        f"Counting closed knight's tours on {args.rows}x{args.cols} via "
        f"half-board decomposition (method={args.method}, "
        f"workers={args.workers or 'cpu'})..."
    )
    t0 = time.time()
    if args.method == "v4":
        from compose_v4 import count_closed_tours_v4 as fn
        n = fn(args.rows, args.cols, n_workers=args.workers)
    elif args.method == "v5":
        from compose_v5 import count_closed_tours_v5 as fn
        n = fn(args.rows, args.cols, n_workers=args.workers, verbose=True)
    else:
        from compose_v6 import count_closed_tours_v6 as fn
        n = fn(args.rows, args.cols, n_workers=args.workers, verbose=True)
    dt = time.time() - t0
    print(f"  count = {n:,}")
    print(f"  time  = {dt:.1f}s")
    if args.rows == 8 and args.cols == 8:
        if n == EXPECTED_8x8:
            print("  OK: matches OEIS A001230 a(4) = 13,267,364,410,532")
            return 0
        else:
            print(f"  FAIL: expected {EXPECTED_8x8:,}, got {n:,}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
