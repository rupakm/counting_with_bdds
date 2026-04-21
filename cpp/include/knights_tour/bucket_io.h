#pragma once

#include "types.h"
#include <string>

namespace knights_tour {

// Binary bucket file format:
//   Magic: "KTBK" (4 bytes)
//   Version: uint32 = 1
//   rows, cols: uint32 each
//   n_boundary_L: uint32, then n_boundary_L x uint8
//   n_boundary_U: uint32, then n_boundary_U x uint8
//   n_crossings: uint32, then n_crossings x (uint8, uint8)
//   Bucket L: n_profiles x { profile + n_entries x { n_edges, edges, count } }
//   Bucket U: same format

struct BucketFile {
    int rows, cols;
    std::vector<Vertex> boundary_L, boundary_U;
    std::vector<Edge> crossings;
    Bucket bucket_L, bucket_U;
};

// Read bucket data from binary file.
BucketFile read_bucket_file(const std::string& path);

// Write bucket data to binary file.
void write_bucket_file(const std::string& path, const BucketFile& data);

} // namespace knights_tour
