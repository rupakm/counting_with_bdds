"""Entry point: count closed knight's tours on small boards via decomposition.

Usage:
    .venv/bin/python main.py [rows] [cols]     # default 6 6

For 6x6, prints the published value 9,862.
For 8x8, the decomposition works in principle but Python iteration of
the ~85M half-tours per half plus pair composition takes longer than
this session allows; see README / compose.py for notes.
"""

from __future__ import annotations

import sys
import time

from compose import count_closed_tours_decomposed


def main(argv: list[str]) -> int:
    rows, cols = 6, 6
    if len(argv) >= 3:
        rows, cols = int(argv[1]), int(argv[2])
    print(f"Counting closed knight's tours on {rows}x{cols} via half-board decomposition...")
    t = time.time()
    n = count_closed_tours_decomposed(rows, cols)
    dt = time.time() - t
    print(f"  count = {n:,}")
    print(f"  time  = {dt:.2f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
