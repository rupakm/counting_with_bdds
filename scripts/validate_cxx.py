#!/usr/bin/env python3
"""Cross-validate C++ compose kernel against Python reference on 6x6.

Usage:
    python scripts/validate_cxx.py [rows] [cols]

Default: 6 6 (expected answer: 9862)
"""
from __future__ import annotations

import os
import sys
import time

# Add project root to path.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Add build directory to path for the pybind11 module.
build_dir = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "cpp", "build"
)
sys.path.insert(0, build_dir)

from collections import Counter

from graphillion import GraphSet

from compose import _bucket_by_profile
from compose_v2 import _matching_of_path_structure
from half_tours import half_tour_structures, split_board


def validate_per_profile(rows: int, cols: int):
    """Validate that C++ work_one_profile_L matches Python for every profile."""
    try:
        import knights_tour_cxx as cxx
    except ImportError:
        print("ERROR: knights_tour_cxx module not found.")
        print(f"Build it first: cd cpp && mkdir -p build && cd build && cmake .. && make")
        sys.exit(1)

    print(f"Validating {rows}x{cols} board per-profile...")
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
    max_vertex = rows * cols - 1

    # Set Graphillion universe for Python reference.
    GraphSet.set_universe(crossings)

    # Import Python reference.
    from compose_v6 import _set_shared_state, _work_one_profile_L as py_work

    _set_shared_state(
        bucket_L, bucket_U, b_L_sorted, b_U_sorted,
        frozenset(split.boundary_U), tuple(crossings)
    )

    # Convert buckets for C++ binding.
    py_bucket_L = {
        prof: entries for prof, entries in bucket_L.items()
    }
    py_bucket_U = {
        prof: entries for prof, entries in bucket_U.items()
    }

    total_py = 0
    total_cxx = 0
    n_profiles = len(bucket_L)
    mismatches = 0

    for idx, prof_L in enumerate(bucket_L.keys()):
        t0 = time.time()
        py_result = py_work(prof_L)
        py_time = time.time() - t0

        t0 = time.time()
        cxx_result = cxx.work_one_profile_L(
            list(prof_L), py_bucket_L, py_bucket_U,
            list(b_L_sorted), list(b_U_sorted),
            crossings, max_vertex
        )
        cxx_time = time.time() - t0

        total_py += py_result
        total_cxx += cxx_result

        status = "OK" if py_result == cxx_result else "MISMATCH"
        if py_result != cxx_result:
            mismatches += 1
            print(f"  [{idx+1}/{n_profiles}] prof_L={prof_L}: "
                  f"py={py_result} cxx={cxx_result} {status} "
                  f"(py={py_time:.3f}s cxx={cxx_time:.3f}s)")
        elif (idx + 1) % 500 == 0 or idx == 0:
            print(f"  [{idx+1}/{n_profiles}] partial_py={total_py} "
                  f"partial_cxx={total_cxx}")

    print()
    print(f"  Total Python:  {total_py}")
    print(f"  Total C++:     {total_cxx}")
    print(f"  Mismatches:    {mismatches}/{n_profiles}")

    if total_py == total_cxx and mismatches == 0:
        print(f"  PASS - all {n_profiles} profiles match")
    else:
        print(f"  FAIL")
        sys.exit(1)


def validate_end_to_end(rows: int, cols: int):
    """Quick end-to-end check using binary export + C++ compose."""
    try:
        import knights_tour_cxx as cxx
    except ImportError:
        print("Skipping end-to-end (knights_tour_cxx not available)")
        return

    from scripts.export_buckets import export_buckets
    bucket_path = f"/tmp/test_buckets_{rows}x{cols}.bin"
    export_buckets(rows, cols, bucket_path)

    result = cxx.compose_parallel_from_file(bucket_path, workers=1, verbose=True)
    expected = {(4, 4): 0, (5, 5): 0, (6, 6): 9862}
    exp = expected.get((rows, cols))
    if exp is not None:
        if result == exp:
            print(f"  End-to-end PASS: {result} == {exp}")
        else:
            print(f"  End-to-end FAIL: {result} != {exp}")
            sys.exit(1)
    else:
        print(f"  End-to-end result: {result} (no expected value to check)")

    os.unlink(bucket_path)


if __name__ == "__main__":
    rows = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    cols = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    validate_per_profile(rows, cols)
