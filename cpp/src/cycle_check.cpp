#include "knights_tour/cycle_check.h"

#include <algorithm>
#include <cstring>

namespace knights_tour {

Matching canonicalize_matching(
    const Matching& edges,
    const uint8_t* v_to_i) {

    Matching out;
    for (int i = 0; i < edges.size(); i++) {
        auto [u, v] = edges[i];
        uint8_t iu = v_to_i[u], iv = v_to_i[v];
        if (iu > iv) std::swap(iu, iv);
        out.data[out.count++] = {iu, iv};
    }
    out.sort();
    return out;
}

bool single_cycle_fast(
    int n,
    const Matching& pi_edges,
    const Matching& beta_edges) {

    if (n == 0) return false;

    // adj[i] holds up to 2 neighbors.
    int adj_a[32], adj_b[32];
    std::memset(adj_a, -1, n * sizeof(int));
    std::memset(adj_b, -1, n * sizeof(int));

    for (int k = 0; k < pi_edges.size(); k++) {
        auto [i, j] = pi_edges[k];
        if (adj_a[i] == -1) adj_a[i] = j; else adj_b[i] = j;
        if (adj_a[j] == -1) adj_a[j] = i; else adj_b[j] = i;
    }
    for (int k = 0; k < beta_edges.size(); k++) {
        auto [i, j] = beta_edges[k];
        if (adj_a[i] == -1) adj_a[i] = j; else adj_b[i] = j;
        if (adj_a[j] == -1) adj_a[j] = i; else adj_b[j] = i;
    }

    // Every vertex must have degree 2.
    for (int v = 0; v < n; v++) {
        if (adj_b[v] == -1) return false;
    }

    int prev = -1;
    int cur = 0;
    int count = 0;
    while (true) {
        int nxt = (adj_a[cur] != prev) ? adj_a[cur] : adj_b[cur];
        prev = cur;
        cur = nxt;
        count++;
        if (cur == 0) return count == n;
        if (count > n) return false;
    }
}

std::pair<bool, Matching> path_structure_of_alpha_betaL(
    const Matching& alpha,
    const Matching& beta_L,
    const Vertex* V_match_L,
    int n_vmatch_L,
    const Vertex* V_match_U,
    int n_vmatch_U,
    int max_vertex) {

    // Union-find on stack (only init 0..max_vertex).
    int parent[256];
    for (int i = 0; i <= max_vertex; i++) parent[i] = i;

    auto find = [&](int x) -> int {
        while (parent[x] != x) {
            parent[x] = parent[parent[x]];
            x = parent[x];
        }
        return x;
    };

    auto unite = [&](int a, int b) {
        a = find(a);
        b = find(b);
        if (a != b) parent[a] = b;
    };

    // Union all edges.
    for (int i = 0; i < alpha.size(); i++) {
        auto [u, v] = alpha[i];
        unite(u, v);
    }
    for (int i = 0; i < beta_L.size(); i++) {
        auto [u, v] = beta_L[i];
        unite(u, v);
    }

    // Count V_match_U vertices per root. Track first U vertex per root.
    uint8_t u_count[256];
    Vertex u_first[256];
    std::memset(u_count, 0, max_vertex + 1);

    for (int i = 0; i < n_vmatch_U; i++) {
        int r = find(V_match_U[i]);
        if (u_count[r] == 0) u_first[r] = V_match_U[i];
        u_count[r]++;
        if (u_count[r] > 2) return {true, {}};
    }

    // Check V_match_L: if any component has 0 V_match_U -> cycle.
    for (int i = 0; i < n_vmatch_L; i++) {
        int r = find(V_match_L[i]);
        if (u_count[r] == 0) return {true, {}};
    }

    // Build pi_path: pair V_match_U vertices by root.
    Matching pi_path;
    bool seen_root[256];
    std::memset(seen_root, 0, max_vertex + 1);

    for (int i = 0; i < n_vmatch_U; i++) {
        int r = find(V_match_U[i]);
        if (u_count[r] != 2) return {true, {}};
        if (!seen_root[r]) {
            seen_root[r] = true;
        } else {
            // Second U vertex for this root -> pi_path edge.
            pi_path.push(u_first[r], V_match_U[i]);
        }
    }

    pi_path.sort();
    return {false, pi_path};
}

} // namespace knights_tour
