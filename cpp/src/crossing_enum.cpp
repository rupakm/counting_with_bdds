#include "knights_tour/crossing_enum.h"

#include <algorithm>

namespace knights_tour {

std::vector<NormalizedCrossing> normalize_crossings(
    const std::vector<Edge>& crossings,
    const std::vector<Vertex>& b_L_sorted,
    const std::vector<Vertex>& b_U_sorted) {

    // Build lookup: vertex -> is in L boundary, is in U boundary.
    bool in_L[256] = {};
    bool in_U[256] = {};
    uint8_t l_idx_map[256] = {};
    uint8_t u_idx_map[256] = {};

    for (int i = 0; i < static_cast<int>(b_L_sorted.size()); i++) {
        in_L[b_L_sorted[i]] = true;
        l_idx_map[b_L_sorted[i]] = static_cast<uint8_t>(i);
    }
    for (int i = 0; i < static_cast<int>(b_U_sorted.size()); i++) {
        in_U[b_U_sorted[i]] = true;
        u_idx_map[b_U_sorted[i]] = static_cast<uint8_t>(i);
    }

    std::vector<NormalizedCrossing> result;
    result.reserve(crossings.size());
    for (auto [u, v] : crossings) {
        Vertex l, uv;
        if (in_L[u] && in_U[v]) {
            l = u;
            uv = v;
        } else {
            l = v;
            uv = u;
        }
        result.push_back({l, uv, l_idx_map[l], u_idx_map[uv]});
    }
    return result;
}

} // namespace knights_tour
