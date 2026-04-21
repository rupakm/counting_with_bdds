#pragma once

#include "types.h"

namespace knights_tour {

// True if the crossing subset C contains a connected component consisting
// entirely of req=2 vertices (a "singleton cycle" that can't be part of
// the Hamiltonian cycle).
//
// req_arr[v] gives the degree requirement for vertex v.
// max_vertex is the maximum vertex id that may appear in edges.
bool has_singleton_cycle(
    const Edge* edges,
    int n_edges,
    const uint8_t* req_arr,
    int max_vertex);

// Collapse each crossing-path into a single edge between its two V_match
// endpoints (vertices with req == 1). Returns the resulting matching.
//
// Precondition: no singleton cycle in edges (call has_singleton_cycle first).
Matching alpha_of_crossings(
    const Edge* edges,
    int n_edges,
    const uint8_t* req_arr,
    int max_vertex);

} // namespace knights_tour
