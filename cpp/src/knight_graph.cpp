#include "knights_tour/knight_graph.h"

#include <algorithm>

namespace knights_tour {

static constexpr int KNIGHT_MOVES[][2] = {
    {-2, -1}, {-2, 1}, {-1, -2}, {-1, 2},
    {1, -2},  {1, 2},  {2, -1},  {2, 1},
};

static inline int square_index(int r, int c, int cols) {
    return r * cols + c;
}

std::vector<Edge> knight_edges(int rows, int cols) {
    std::vector<Edge> edges;
    for (int r = 0; r < rows; r++) {
        for (int c = 0; c < cols; c++) {
            int u = square_index(r, c, cols);
            for (auto [dr, dc] : KNIGHT_MOVES) {
                int nr = r + dr, nc = c + dc;
                if (nr >= 0 && nr < rows && nc >= 0 && nc < cols) {
                    int v = square_index(nr, nc, cols);
                    if (u < v) {
                        edges.push_back(
                            {static_cast<Vertex>(u), static_cast<Vertex>(v)});
                    }
                }
            }
        }
    }
    return edges;
}

BoardSplit split_board(int rows, int cols) {
    int mid = rows / 2;
    auto in_L = [&](int v) { return v / cols < mid; };

    int n = rows * cols;
    std::vector<Vertex> L_verts, U_verts;
    for (int v = 0; v < n; v++) {
        if (in_L(v))
            L_verts.push_back(static_cast<Vertex>(v));
        else
            U_verts.push_back(static_cast<Vertex>(v));
    }

    auto edges = knight_edges(rows, cols);
    std::vector<Edge> L_edges, U_edges, crossing;
    for (auto e : edges) {
        bool e0L = in_L(e.first), e1L = in_L(e.second);
        if (e0L && e1L)
            L_edges.push_back(e);
        else if (!e0L && !e1L)
            U_edges.push_back(e);
        else
            crossing.push_back(e);
    }

    // Boundary = vertices touched by crossing edges.
    bool is_boundary_L[256] = {};
    bool is_boundary_U[256] = {};
    for (auto [u, v] : crossing) {
        if (in_L(u))
            is_boundary_L[u] = true;
        else
            is_boundary_U[u] = true;
        if (in_L(v))
            is_boundary_L[v] = true;
        else
            is_boundary_U[v] = true;
    }

    std::vector<Vertex> boundary_L, boundary_U, interior_L, interior_U;
    for (auto v : L_verts) {
        if (is_boundary_L[v])
            boundary_L.push_back(v);
        else
            interior_L.push_back(v);
    }
    for (auto v : U_verts) {
        if (is_boundary_U[v])
            boundary_U.push_back(v);
        else
            interior_U.push_back(v);
    }

    std::sort(boundary_L.begin(), boundary_L.end());
    std::sort(boundary_U.begin(), boundary_U.end());

    return BoardSplit{
        rows,       cols,       L_verts,    U_verts,  L_edges,
        U_edges,    crossing,   interior_L, boundary_L,
        interior_U, boundary_U,
    };
}

} // namespace knights_tour
