#pragma once

#include "types.h"
#include <vector>

namespace knights_tour {

// Generate all undirected knight-move edges on an r x c board.
// Each edge (u, v) satisfies u < v.
std::vector<Edge> knight_edges(int rows, int cols);

// Split the board at the horizontal midline into lower/upper halves.
BoardSplit split_board(int rows, int cols);

} // namespace knights_tour
