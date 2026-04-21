"""Cache half-tour Counters to disk so we don't recompute the 85M ZDD
iteration on every 8x8 run.
"""
from __future__ import annotations

import os
import pickle
from collections import Counter

from half_tours import half_tour_structures, split_board
from reflection import upper_counter_by_reflection


CACHE_DIR = os.path.join(os.path.dirname(__file__), "_cache")


def _cache_key(rows: int, cols: int) -> str:
    return f"half_lower_{rows}x{cols}.pkl"


def get_lower_counter(rows: int, cols: int) -> Counter:
    """Load cached Counter for lower half, or compute and cache."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, _cache_key(rows, cols))
    if os.path.exists(path):
        with open(path, "rb") as f:
            return pickle.load(f)
    split = split_board(rows, cols)
    counter = half_tour_structures(
        split.L_vertices, split.L_edges, split.interior_L, split.boundary_L
    )
    with open(path, "wb") as f:
        pickle.dump(counter, f, protocol=pickle.HIGHEST_PROTOCOL)
    return counter


def get_lower_upper_counters(rows: int, cols: int):
    lower = get_lower_counter(rows, cols)
    if rows % 2 == 0:
        upper = upper_counter_by_reflection(lower, rows, cols)
    else:
        split = split_board(rows, cols)
        # For odd rows, upper needs its own computation via U_vertices / U_edges.
        upper = half_tour_structures(
            split.U_vertices, split.U_edges, split.interior_U, split.boundary_U
        )
    return lower, upper
