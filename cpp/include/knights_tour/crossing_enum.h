#pragma once

#include "types.h"
#include <cstring>
#include <vector>

namespace knights_tour {

// Prepare normalized crossings with precomputed index lookups.
std::vector<NormalizedCrossing> normalize_crossings(
    const std::vector<Edge>& crossings,
    const std::vector<Vertex>& b_L_sorted,
    const std::vector<Vertex>& b_U_sorted);

// Enumerate all subsets of crossing edges satisfying:
//   - L boundary vertex i has exactly profile_degree(prof_L, i) incident edges
//   - U boundary vertex j has 0, 1, or 2 incident edges
//
// For each valid subset, calls callback(chosen_edges, n_chosen, u_deg_array).
// chosen_edges[k] = Edge{l_vertex, u_vertex}.
// u_deg_array[j] = degree of U boundary vertex j in the subset.
template <typename Callback>
void enumerate_crossings_for_profile(
    const std::vector<NormalizedCrossing>& crossings,
    int n_L,
    int n_U,
    Profile prof_L,
    Callback&& callback);

} // namespace knights_tour

// --- template implementation ---
namespace knights_tour {

template <typename Callback>
void enumerate_crossings_for_profile(
    const std::vector<NormalizedCrossing>& crossings,
    int n_L,
    int n_U,
    Profile prof_L,
    Callback&& callback) {

    const int n_edges = static_cast<int>(crossings.size());

    // Unpack profile to stack array.
    uint8_t remaining_L[32];
    unpack_profile(prof_L, remaining_L, n_L);

    uint8_t u_deg[32];
    std::memset(u_deg, 0, n_U);

    Edge chosen[64];
    int n_chosen = 0;

    // Precompute suffix counts: l_suffix[idx][l_idx] = count of
    // crossings[idx..] touching L vertex l_idx.
    // Flat layout: l_suffix[idx * n_L + l_idx].
    uint8_t l_suffix[65 * 32];
    std::memset(l_suffix + n_edges * n_L, 0, n_L);
    for (int i = n_edges - 1; i >= 0; i--) {
        std::memcpy(l_suffix + i * n_L, l_suffix + (i + 1) * n_L, n_L);
        l_suffix[i * n_L + crossings[i].l_idx]++;
    }

    // Recursive backtracking.
    struct Recurser {
        const std::vector<NormalizedCrossing>& crossings;
        uint8_t* remaining_L;
        uint8_t* u_deg;
        Edge* chosen;
        int& n_chosen;
        const uint8_t* l_suffix;
        int n_L, n_edges;
        Callback& cb;

        void recurse(int idx) {
            if (idx == n_edges) {
                for (int i = 0; i < n_L; i++) {
                    if (remaining_L[i] != 0) return;
                }
                cb(chosen, n_chosen, u_deg);
                return;
            }

            // Pruning: each L vertex must have enough remaining edges.
            const uint8_t* suffix = l_suffix + idx * n_L;
            for (int i = 0; i < n_L; i++) {
                if (remaining_L[i] > suffix[i]) return;
            }

            // Option 1: skip this edge.
            recurse(idx + 1);

            // Option 2: include this edge.
            auto& e = crossings[idx];
            if (remaining_L[e.l_idx] > 0 && u_deg[e.u_idx] < 2) {
                remaining_L[e.l_idx]--;
                u_deg[e.u_idx]++;
                chosen[n_chosen++] = {e.l_vertex, e.u_vertex};
                recurse(idx + 1);
                --n_chosen;
                u_deg[e.u_idx]--;
                remaining_L[e.l_idx]++;
            }
        }
    };

    Recurser r{crossings, remaining_L, u_deg, chosen, n_chosen, l_suffix,
               n_L, n_edges, callback};
    r.recurse(0);
}

} // namespace knights_tour
