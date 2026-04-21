#pragma once

#include "types.h"
#include <unordered_map>
#include <vector>

namespace knights_tour {

// Threshold: precompute S[pi] only when |V_match_U| <= this value.
// Complementary matching count = (k-1)! * 2^(k-1) where n=2k.
// k=6 (n=12) -> 3840; k=7 -> 46080.
constexpr int MAX_PRECOMPUTE_N = 12;

// Per-thread cache entry for a given prof_U.
struct ProfUCacheEntry {
    Vertex V_match_U[32];              // sorted vertices
    uint8_t n_vmatch_U = 0;
    uint8_t v_to_i[256];              // vertex -> index in V_match_U
    // Precomputed S: canonical pi -> sum of n_U for compatible beta_U.
    // Empty if use_fallback is true.
    std::unordered_map<Matching, int64_t, MatchingHash> S;
    // Fallback: list of (canonical_beta_U, n_U) for direct checking.
    std::vector<std::pair<Matching, int64_t>> fallback_betas;
    bool use_fallback;
};

using ProfUCache = LRUCache<Profile, ProfUCacheEntry>;

// Process one prof_L task. Returns the partial tour count contribution.
int64_t work_one_profile_L(
    Profile prof_L,
    const Bucket& bucket_L,
    const Bucket& bucket_U,
    const std::vector<Vertex>& b_L_sorted,
    const std::vector<Vertex>& b_U_sorted,
    const std::vector<NormalizedCrossing>& norm_crossings,
    int max_vertex,
    ProfUCache& cache);

} // namespace knights_tour
