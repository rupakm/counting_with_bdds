#pragma once

#include "types.h"
#include <string>

namespace knights_tour {

struct ComposeOptions {
    int n_workers = 0;          // 0 = auto-detect
    bool verbose = false;
    std::string checkpoint_path;
    double checkpoint_every_sec = 60.0;
    int cache_max_entries = 50000;
};

// Top-level parallel compose: process all prof_L tasks.
// bucket_file_path: path to binary bucket file.
int64_t compose_parallel(
    const std::string& bucket_file_path,
    const ComposeOptions& opts);

// Overload that takes pre-loaded data.
int64_t compose_parallel(
    const Bucket& bucket_L,
    const Bucket& bucket_U,
    const std::vector<Vertex>& boundary_L,
    const std::vector<Vertex>& boundary_U,
    const std::vector<Edge>& crossings,
    int rows, int cols,
    const ComposeOptions& opts);

} // namespace knights_tour
