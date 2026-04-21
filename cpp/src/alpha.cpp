#include "knights_tour/alpha.h"

#include <algorithm>
#include <cstring>

namespace knights_tour {

bool has_singleton_cycle(
    const Edge* edges,
    int n_edges,
    const uint8_t* req_arr,
    int max_vertex) {

    // Build adjacency using fixed arrays (each vertex has degree <= 2).
    int8_t adj_a[256], adj_b[256];
    std::memset(adj_a, -1, max_vertex + 1);
    std::memset(adj_b, -1, max_vertex + 1);

    for (int i = 0; i < n_edges; i++) {
        auto [u, v] = edges[i];
        if (adj_a[u] == -1) adj_a[u] = static_cast<int8_t>(v);
        else adj_b[u] = static_cast<int8_t>(v);
        if (adj_a[v] == -1) adj_a[v] = static_cast<int8_t>(u);
        else adj_b[v] = static_cast<int8_t>(u);
    }

    // Find connected components via DFS on stack.
    bool visited[256];
    std::memset(visited, 0, max_vertex + 1);
    Vertex stack[256];

    for (int i = 0; i < n_edges; i++) {
        for (Vertex start : {edges[i].first, edges[i].second}) {
            if (visited[start]) continue;

            bool all_req2 = true;
            int sp = 0;
            stack[sp++] = start;
            visited[start] = true;

            while (sp > 0) {
                Vertex x = stack[--sp];
                if (req_arr[x] != 2) all_req2 = false;
                if (adj_a[x] >= 0 && !visited[static_cast<uint8_t>(adj_a[x])]) {
                    visited[static_cast<uint8_t>(adj_a[x])] = true;
                    stack[sp++] = static_cast<Vertex>(adj_a[x]);
                }
                if (adj_b[x] >= 0 && !visited[static_cast<uint8_t>(adj_b[x])]) {
                    visited[static_cast<uint8_t>(adj_b[x])] = true;
                    stack[sp++] = static_cast<Vertex>(adj_b[x]);
                }
            }

            if (all_req2) return true;
        }
    }
    return false;
}

Matching alpha_of_crossings(
    const Edge* edges,
    int n_edges,
    const uint8_t* req_arr,
    int max_vertex) {

    // Build adjacency (each vertex has at most degree 2 in crossings).
    int8_t adj_a[256], adj_b[256];
    std::memset(adj_a, -1, max_vertex + 1);
    std::memset(adj_b, -1, max_vertex + 1);

    for (int i = 0; i < n_edges; i++) {
        auto [u, v] = edges[i];
        if (adj_a[u] == -1)
            adj_a[u] = static_cast<int8_t>(v);
        else
            adj_b[u] = static_cast<int8_t>(v);
        if (adj_a[v] == -1)
            adj_a[v] = static_cast<int8_t>(u);
        else
            adj_b[v] = static_cast<int8_t>(u);
    }

    Matching pairs;
    bool visited[256];
    std::memset(visited, 0, max_vertex + 1);

    // V_match vertex = req_arr[v] == 1.
    for (int start = 0; start <= max_vertex; start++) {
        if (req_arr[start] != 1 || visited[start] || adj_a[start] == -1)
            continue;

        // Walk from this V_match vertex until we hit another V_match vertex.
        visited[start] = true;
        int prev = -1;
        int cur = start;
        while (true) {
            int nxt = -1;
            if (adj_a[cur] != -1 && adj_a[cur] != prev)
                nxt = adj_a[cur];
            else if (adj_b[cur] != -1 && adj_b[cur] != prev)
                nxt = adj_b[cur];

            if (nxt == -1) break;
            prev = cur;
            cur = nxt;
            if (req_arr[cur] == 1) {
                visited[cur] = true;
                pairs.push(static_cast<Vertex>(start),
                           static_cast<Vertex>(cur));
                break;
            }
        }
    }

    pairs.sort();
    return pairs;
}

} // namespace knights_tour
