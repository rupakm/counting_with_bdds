#include "knights_tour/compose_kernel.h"

#include "knights_tour/alpha.h"
#include "knights_tour/crossing_enum.h"
#include "knights_tour/cycle_check.h"

#include <algorithm>
#include <cstring>
#include <unordered_map>

namespace knights_tour {

// Precompute S[pi] for a given prof_U.
// S[pi_canonical] = sum of n_U over beta_U in bucket where (pi + beta_U)
// is a single Hamiltonian cycle on V_match_U.
static ProfUCacheEntry build_cache_entry(
    Profile prof_U,
    const std::vector<BucketEntry>& items_U,
    const std::vector<Vertex>& b_U_sorted) {

    ProfUCacheEntry entry;
    entry.n_vmatch_U = 0;

    int n_boundary_U = static_cast<int>(b_U_sorted.size());

    // Compute V_match_U: U boundary vertices with prof_U degree == 1.
    for (int i = 0; i < n_boundary_U; i++) {
        if (profile_degree(prof_U, i) == 1) {
            entry.V_match_U[entry.n_vmatch_U++] = b_U_sorted[i];
        }
    }
    std::memset(entry.v_to_i, 0, sizeof(entry.v_to_i));
    for (int i = 0; i < entry.n_vmatch_U; i++) {
        entry.v_to_i[entry.V_match_U[i]] = static_cast<uint8_t>(i);
    }

    int n = entry.n_vmatch_U;

    if (n == 0 || n > MAX_PRECOMPUTE_N) {
        entry.use_fallback = true;
        // Build fallback beta list.
        for (auto& be : items_U) {
            Matching beta_canon = canonicalize_matching(be.matching, entry.v_to_i);
            if (beta_canon.size() == n / 2) {
                entry.fallback_betas.push_back({beta_canon, be.count});
            }
        }
        return entry;
    }

    entry.use_fallback = false;

    // Precompute S: for each beta_U, enumerate complementary matchings.
    for (auto& be : items_U) {
        Matching beta_canon = canonicalize_matching(be.matching, entry.v_to_i);
        if (beta_canon.size() != n / 2) continue;

        enumerate_complementary_matchings(n, beta_canon,
            [&](const Matching& pi_canonical) {
                entry.S[pi_canonical] += be.count;
            });
    }

    return entry;
}

int64_t work_one_profile_L(
    Profile prof_L,
    const Bucket& bucket_L,
    const Bucket& bucket_U,
    const std::vector<Vertex>& b_L_sorted,
    const std::vector<Vertex>& b_U_sorted,
    const std::vector<NormalizedCrossing>& norm_crossings,
    int max_vertex,
    ProfUCache& cache) {

    auto it_L = bucket_L.find(prof_L);
    if (it_L == bucket_L.end()) return 0;
    const auto& items_L = it_L->second;

    int n_L = static_cast<int>(b_L_sorted.size());
    int n_U = static_cast<int>(b_U_sorted.size());

    // Build req_L array (stable for this prof_L).
    uint8_t req_L_arr[256];
    std::memset(req_L_arr, 0, max_vertex + 1);
    for (int i = 0; i < n_L; i++) {
        req_L_arr[b_L_sorted[i]] = static_cast<uint8_t>(profile_degree(prof_L, i));
    }

    // Precompute V_match_L (boundary vertices with req==1).
    Vertex V_match_L_arr[32];
    int n_vmatch_L = 0;
    for (int i = 0; i < n_L; i++) {
        if (profile_degree(prof_L, i) == 1) {
            V_match_L_arr[n_vmatch_L++] = b_L_sorted[i];
        }
    }

    // Alpha table: prof_U -> { alpha_matching -> count }.
    std::unordered_map<Profile,
        std::unordered_map<Matching, int64_t, MatchingHash>> alpha_table;

    // Phase 1: Enumerate crossing subsets for this prof_L.
    enumerate_crossings_for_profile(norm_crossings, n_L, n_U, prof_L,
        [&](const Edge* chosen, int n_chosen, const uint8_t* u_deg) {
            // Pack u_deg into prof_U.
            Profile prof_U = pack_profile(u_deg, n_U);

            if (bucket_U.find(prof_U) == bucket_U.end()) return;

            // Build combined req array.
            uint8_t req_arr[256];
            std::memcpy(req_arr, req_L_arr, max_vertex + 1);
            for (int i = 0; i < n_U; i++) {
                req_arr[b_U_sorted[i]] = u_deg[i];
            }

            // Check for singleton cycles.
            if (has_singleton_cycle(chosen, n_chosen, req_arr, max_vertex))
                return;

            // Compute alpha (V_match vertices are those with req==1).
            Matching alpha = alpha_of_crossings(
                chosen, n_chosen, req_arr, max_vertex);

            alpha_table[prof_U][alpha] += 1;
        });

    // Phase 2: compose alpha table with bucket entries.
    int64_t partial = 0;

    for (auto& [prof_U, alphas] : alpha_table) {
        // Look up or compute cache entry for this prof_U.
        ProfUCacheEntry* entry = cache.get(prof_U);
        if (!entry) {
            auto it_U = bucket_U.find(prof_U);
            if (it_U == bucket_U.end()) continue;
            ProfUCacheEntry new_entry =
                build_cache_entry(prof_U, it_U->second, b_U_sorted);
            bool should_cache = !new_entry.use_fallback;
            if (should_cache) {
                cache.put(prof_U, std::move(new_entry));
                entry = cache.get(prof_U);
            } else {
                // Process inline (fallback path).
                int n = new_entry.n_vmatch_U;

                // Accumulate W.
                std::unordered_map<Matching, int64_t, MatchingHash> W;
                for (auto& [alpha, c_a] : alphas) {
                    for (auto& be : items_L) {
                        auto [has_cycle, pi_path] =
                            path_structure_of_alpha_betaL(
                                alpha, be.matching,
                                V_match_L_arr, n_vmatch_L,
                                new_entry.V_match_U, new_entry.n_vmatch_U,
                                max_vertex);
                        if (has_cycle) continue;
                        Matching pi_canon =
                            canonicalize_matching(pi_path, new_entry.v_to_i);
                        W[pi_canon] += c_a * be.count;
                    }
                }
                if (W.empty()) continue;

                // Fallback: direct single_cycle check.
                for (auto& [pi_canon, w] : W) {
                    int64_t tot_u = 0;
                    for (auto& [beta_canon, n_U_count] :
                         new_entry.fallback_betas) {
                        if (single_cycle_fast(n, pi_canon, beta_canon)) {
                            tot_u += n_U_count;
                        }
                    }
                    partial += w * tot_u;
                }
                continue;
            }
        }

        int n = entry->n_vmatch_U;

        // Accumulate W[pi_canonical].
        std::unordered_map<Matching, int64_t, MatchingHash> W;
        for (auto& [alpha, c_a] : alphas) {
            for (auto& be : items_L) {
                auto [has_cycle, pi_path] = path_structure_of_alpha_betaL(
                    alpha, be.matching,
                    V_match_L_arr, n_vmatch_L,
                    entry->V_match_U, entry->n_vmatch_U,
                    max_vertex);
                if (has_cycle) continue;
                Matching pi_canon =
                    canonicalize_matching(pi_path, entry->v_to_i);
                W[pi_canon] += c_a * be.count;
            }
        }
        if (W.empty()) continue;

        if (!entry->use_fallback) {
            // Use precomputed S.
            for (auto& [pi_canon, w] : W) {
                auto sit = entry->S.find(pi_canon);
                if (sit != entry->S.end()) {
                    partial += w * sit->second;
                }
            }
        } else {
            // Fallback: direct single_cycle check.
            for (auto& [pi_canon, w] : W) {
                int64_t tot_u = 0;
                for (auto& [beta_canon, n_U_count] : entry->fallback_betas) {
                    if (single_cycle_fast(n, pi_canon, beta_canon)) {
                        tot_u += n_U_count;
                    }
                }
                partial += w * tot_u;
            }
        }
    }

    return partial;
}

} // namespace knights_tour
