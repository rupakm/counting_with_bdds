#pragma once

#include "types.h"
#include <algorithm>
#include <utility>

namespace knights_tour {

// Map a vertex-labelled matching to canonical index-space (i, j) pairs
// with i < j. v_to_i[v] gives the index for vertex v.
Matching canonicalize_matching(
    const Matching& edges,
    const uint8_t* v_to_i);

// True iff (pi_edges + beta_edges) forms a single n-cycle on {0..n-1}.
// Both must be perfect matchings on n vertices (n even, |pi|=|beta|=n/2).
bool single_cycle_fast(
    int n,
    const Matching& pi_edges,
    const Matching& beta_edges);

// Decompose (alpha + beta_L) on V_match = V_match_L | V_match_U into
// connected components. Each valid component has exactly 2 V_match_U
// endpoints (producing a pi_path edge). Returns (has_cycle, pi_path).
//
// has_cycle is true if any component has 0 or !=2 V_match_U endpoints.
std::pair<bool, Matching> path_structure_of_alpha_betaL(
    const Matching& alpha,
    const Matching& beta_L,
    const Vertex* V_match_L,
    int n_vmatch_L,
    const Vertex* V_match_U,
    int n_vmatch_U,
    int max_vertex);

// Enumerate all perfect matchings pi on {0..n-1} such that
// (beta_edges_idx + pi) forms a single Hamiltonian n-cycle.
// Calls callback(pi_canonical) for each.
// Total count = (k-1)! * 2^(k-1) where n = 2k.
template <typename Callback>
void enumerate_complementary_matchings(
    int n,
    const Matching& beta_edges_idx,
    Callback&& callback);

} // namespace knights_tour

// --- template implementation ---
namespace knights_tour {

template <typename Callback>
void enumerate_complementary_matchings(
    int n,
    const Matching& beta_edges_idx,
    Callback&& callback) {

    // Build beta adjacency on stack.
    int beta_adj[32];
    for (int i = 0; i < n; i++) beta_adj[i] = -1;
    for (int k = 0; k < beta_edges_idx.size(); k++) {
        auto [a, b] = beta_edges_idx[k];
        beta_adj[a] = b;
        beta_adj[b] = a;
    }
    // Every vertex must appear in exactly one beta edge.
    for (int i = 0; i < n; i++) {
        if (beta_adj[i] == -1) return;
    }

    int start = 0;
    int first_end = beta_adj[start];
    uint32_t visited = (1u << start) | (1u << first_end);
    Matching pi_edges;

    // Recursive DFS: cur is the last vertex of a beta-edge, extend with pi.
    struct Recurser {
        int n, start;
        int* beta_adj;
        Matching& pi_edges;
        Callback& cb;

        void recurse(int cur, uint32_t visited_mask) {
            uint32_t remaining = ((1u << n) - 1) & ~visited_mask;
            if (remaining == 0) {
                // Close cycle: pi-edge from cur back to start.
                pi_edges.push(static_cast<uint8_t>(cur),
                              static_cast<uint8_t>(start));
                Matching sorted_pi = pi_edges;
                sorted_pi.sort();
                cb(sorted_pi);
                pi_edges.pop();
                return;
            }
            // Try each unvisited vertex as pi-partner of cur.
            uint32_t r = remaining;
            while (r) {
                int nxt = __builtin_ctz(r);
                r &= r - 1;
                pi_edges.push(static_cast<uint8_t>(cur),
                              static_cast<uint8_t>(nxt));
                int end = beta_adj[nxt];
                uint32_t new_vis = visited_mask | (1u << nxt) | (1u << end);
                recurse(end, new_vis);
                pi_edges.pop();
            }
        }
    };

    Recurser rec{n, start, beta_adj, pi_edges, callback};
    rec.recurse(first_end, visited);
}

} // namespace knights_tour
