#!/usr/bin/env python3
"""Export Python pickle bucket data to binary format for the C++ compose kernel.

Usage:
    python scripts/export_buckets.py [rows] [cols] [output_path]

Default: 8 8 _cache/buckets_8x8.bin
"""
from __future__ import annotations

import os
import struct
import sys

# Add project root to path.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cache_half import get_lower_upper_counters
from compose import _bucket_by_profile
from half_tours import split_board


def write_u8(f, v: int) -> None:
    f.write(struct.pack("B", v))


def write_u32(f, v: int) -> None:
    f.write(struct.pack("<I", v))


def write_i64(f, v: int) -> None:
    f.write(struct.pack("<q", v))


def write_bucket(f, bucket: dict, n_boundary: int) -> None:
    write_u32(f, len(bucket))
    for prof, entries in bucket.items():
        for i in range(n_boundary):
            write_u8(f, prof[i])
        write_u32(f, len(entries))
        for path_structure, count in entries:
            # Extract matching: non-trivial pairs (length 2).
            matching = sorted(
                (min(p), max(p))
                for p in path_structure
                if len(p) == 2
            )
            write_u8(f, len(matching))
            for u, v in matching:
                write_u8(f, u)
                write_u8(f, v)
            write_i64(f, count)


def export_buckets(rows: int, cols: int, output_path: str) -> None:
    print(f"Exporting buckets for {rows}x{cols} board to {output_path}")

    split = split_board(rows, cols)
    print(f"  boundary_L: {len(split.boundary_L)} vertices")
    print(f"  boundary_U: {len(split.boundary_U)} vertices")
    print(f"  crossings:  {len(split.crossing)} edges")

    print("  Loading half-tour counters...")
    lower, upper = get_lower_upper_counters(rows, cols)
    print(f"  |lower| = {len(lower):,}  |upper| = {len(upper):,}")

    bucket_L = _bucket_by_profile(lower, split.boundary_L)
    bucket_U = _bucket_by_profile(upper, split.boundary_U)
    print(f"  bucket_L: {len(bucket_L):,} profiles")
    print(f"  bucket_U: {len(bucket_U):,} profiles")
    del lower, upper

    b_L_sorted = tuple(sorted(split.boundary_L))
    b_U_sorted = tuple(sorted(split.boundary_U))

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "wb") as f:
        # Magic + version.
        f.write(b"KTBK")
        write_u32(f, 1)

        # Board dimensions.
        write_u32(f, rows)
        write_u32(f, cols)

        # Boundary L.
        write_u32(f, len(b_L_sorted))
        for v in b_L_sorted:
            write_u8(f, v)

        # Boundary U.
        write_u32(f, len(b_U_sorted))
        for v in b_U_sorted:
            write_u8(f, v)

        # Crossings.
        crossings = list(split.crossing)
        write_u32(f, len(crossings))
        for u, v in crossings:
            write_u8(f, u)
            write_u8(f, v)

        # Buckets.
        write_bucket(f, bucket_L, len(b_L_sorted))
        write_bucket(f, bucket_U, len(b_U_sorted))

    file_size = os.path.getsize(output_path)
    print(f"  Written {file_size:,} bytes to {output_path}")


if __name__ == "__main__":
    rows = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    cols = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    default_out = f"_cache/buckets_{rows}x{cols}.bin"
    output = sys.argv[3] if len(sys.argv) > 3 else default_out
    export_buckets(rows, cols, output)
