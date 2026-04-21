"""Tests for the alpha-factored composer.

See DESIGN_8x8.md for the algebra. Key ideas:
- Collapse each C-path (crossing subset path) to a single edge between its
  two req=1 endpoints -> alpha(C), a perfect matching on V_match.
- Single-cycle iff beta_L + beta_U + alpha forms a Hamiltonian cycle on V_match
  AND C has no pure-singleton cycle.
"""
from __future__ import annotations

from compose_v2 import (
    alpha_of_crossings,
    count_closed_tours_alpha,
    has_singleton_cycle,
    is_hamiltonian_cycle_on_vmatch,
)


def test_alpha_of_simple_crossing_is_identity_matching():
    # C = {(0, 2)} with req[0]=req[2]=1 (both endpoints of one C-path of
    # length 1). alpha should be frozenset({(0, 2)}).
    C = [(0, 2)]
    req = {0: 1, 1: 0, 2: 1, 3: 0}
    # V_match = {0, 2}
    alpha = alpha_of_crossings(C, req, V_match={0, 2})
    assert alpha == frozenset({(0, 2)})


def test_alpha_of_length_two_c_path():
    # C = {(0, 2), (1, 2)}: 0-2-1 where 2 is req=2 (singleton).
    # Contracts to a single edge (0, 1).
    C = [(0, 2), (1, 2)]
    req = {0: 1, 1: 1, 2: 2}
    alpha = alpha_of_crossings(C, req, V_match={0, 1})
    assert alpha == frozenset({(0, 1)})


def test_alpha_of_two_disjoint_paths():
    # C = {(0, 2), (1, 3)}: two length-1 C-paths.
    C = [(0, 2), (1, 3)]
    req = {0: 1, 1: 1, 2: 1, 3: 1}
    alpha = alpha_of_crossings(C, req, V_match={0, 1, 2, 3})
    assert alpha == frozenset({(0, 2), (1, 3)})


def test_has_singleton_cycle_detects_pure_singleton_4cycle():
    # C = {(0,2),(2,1),(1,3),(3,0)}: a 4-cycle visiting 0-2-1-3-0.
    # If req[0..3] are all 2 (all singletons), C contains a 4-cycle
    # that has no V_match vertex to break it.
    C = [(0, 2), (1, 2), (1, 3), (0, 3)]
    req = {0: 2, 1: 2, 2: 2, 3: 2}
    assert has_singleton_cycle(C, req) is True


def test_has_singleton_cycle_false_for_path_through_matchvertex():
    # Same edges but with some req=1 vertices means the cycle is broken.
    C = [(0, 2), (1, 2), (1, 3), (0, 3)]
    req = {0: 1, 1: 2, 2: 2, 3: 2}  # 0 is a match vertex (req=1), but deg=2 -> inconsistent
    # Let's build a valid example instead: a C-path 0-2-1-3-1 is not a simple graph.
    # Instead: C = {(0, 2), (1, 2), (3, 4), (4, 5)}, a simple path with all req=2 internal.
    C = [(0, 2), (1, 2)]
    req = {0: 1, 1: 1, 2: 2}  # a simple path with req=2 internal, req=1 endpoints
    assert has_singleton_cycle(C, req) is False


def test_is_hamiltonian_cycle_simple_4cycle():
    # V_match = {0,1,2,3}, beta = {(0,1),(2,3)}, alpha = {(0,2),(1,3)}.
    # Union: edges (0-1)(2-3)(0-2)(1-3). Each vertex deg 2.
    # Walk from 0: 0-1 (beta)-3 (alpha)-2 (beta)-0 (alpha). 4-cycle.
    assert is_hamiltonian_cycle_on_vmatch(
        V_match={0, 1, 2, 3},
        beta=frozenset({(0, 1), (2, 3)}),
        alpha=frozenset({(0, 2), (1, 3)}),
    ) is True


def test_is_hamiltonian_cycle_two_disjoint_2cycles():
    # beta = {(0,1),(2,3)}, alpha = {(0,1),(2,3)} (parallel to beta!).
    # Union = two parallel edges on each pair, i.e. two 2-cycles.
    # Not a single cycle.
    assert is_hamiltonian_cycle_on_vmatch(
        V_match={0, 1, 2, 3},
        beta=frozenset({(0, 1), (2, 3)}),
        alpha=frozenset({(0, 1), (2, 3)}),
    ) is False


def test_count_closed_tours_alpha_4x4_has_zero():
    assert count_closed_tours_alpha(4, 4) == 0


def test_count_closed_tours_alpha_5x5_has_zero():
    assert count_closed_tours_alpha(5, 5) == 0


def test_count_closed_tours_alpha_6x6_matches_9862():
    assert count_closed_tours_alpha(6, 6) == 9862


def test_alpha_decomposed_matches_pair_decomposed_on_small_boards():
    from compose import count_closed_tours_decomposed
    for (r, c) in [(4, 4), (5, 5), (6, 6)]:
        assert count_closed_tours_alpha(r, c) == count_closed_tours_decomposed(r, c), (
            f"mismatch on {r}x{c}"
        )
