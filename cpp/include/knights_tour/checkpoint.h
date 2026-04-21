#pragma once

#include "types.h"
#include <cstdint>
#include <optional>
#include <set>
#include <string>
#include <vector>

namespace knights_tour {

struct CheckpointData {
    std::set<Profile> done;
    int64_t partial;
    int rows, cols;
};

// Save checkpoint atomically (write to .tmp then rename).
void save_checkpoint(const std::string& path, const CheckpointData& data);

// Load checkpoint. Returns nullopt if file doesn't exist.
std::optional<CheckpointData> load_checkpoint(const std::string& path);

} // namespace knights_tour
