"""Resumable driver for the 8x8 closed knight's-tour count.

Usage (typical):

    python scripts/run_8x8_resumable.py \
        --workers 16 \
        --checkpoint _cache/ckpt_8x8.pkl

If the checkpoint file exists, compose resumes from the stored
(done, partial) state and only processes the profile_L tasks that
weren't finished yet. A successful run ends with an "OK" or "FAIL"
line that a supervising shell script can grep for.

Note that the half-tour aggregation itself is cached at
``_cache/half_lower_{rows}x{cols}.pkl`` and will be built on the first
run (~28 min wall-clock on a modern laptop for 8x8). To skip that,
copy a prebuilt cache into the ``_cache/`` directory before launching.
"""
from __future__ import annotations

import argparse
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

EXPECTED = {
    (4, 4): 0,
    (5, 5): 0,
    (6, 6): 9862,
    (8, 8): 13_267_364_410_532,
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=8)
    parser.add_argument("--cols", type=int, default=8)
    parser.add_argument("--workers", type=int, default=None)
    parser.add_argument(
        "--checkpoint",
        default=None,
        help="Path to checkpoint pickle. Rerunning the same command "
        "resumes from this file.",
    )
    parser.add_argument(
        "--checkpoint-every-sec",
        type=float,
        default=60.0,
        help="Flush checkpoint at most this often (default 60s).",
    )
    parser.add_argument(
        "--start-method",
        choices=["fork", "spawn", "forkserver"],
        default="fork",
    )
    args = parser.parse_args()

    try:
        mp.set_start_method(args.start_method, force=True)
    except RuntimeError:
        pass

    from compose_v6 import count_closed_tours_v6

    print(
        f"Counting closed knight's tours on {args.rows}x{args.cols} "
        f"(method=v6, workers={args.workers or os.cpu_count()}, "
        f"checkpoint={args.checkpoint or '<none>'})",
        flush=True,
    )
    t0 = time.time()
    n = count_closed_tours_v6(
        args.rows,
        args.cols,
        n_workers=args.workers,
        start_method=args.start_method,
        verbose=True,
        checkpoint_path=args.checkpoint,
        checkpoint_every_sec=args.checkpoint_every_sec,
    )
    dt = time.time() - t0
    print(f"  count = {n:,}", flush=True)
    print(f"  time  = {dt:.1f}s", flush=True)
    expected = EXPECTED.get((args.rows, args.cols))
    if expected is None:
        return 0
    if n == expected:
        print(f"  OK: matches expected = {expected:,}", flush=True)
        return 0
    print(f"  FAIL: expected {expected:,}, got {n:,}", flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
