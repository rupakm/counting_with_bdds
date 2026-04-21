#include "knights_tour/checkpoint.h"

#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <unistd.h>

namespace knights_tour {

static const char CKPT_MAGIC[] = "KTCK";
static const uint32_t CKPT_VERSION = 2;

void save_checkpoint(const std::string& path, const CheckpointData& data) {
    std::string tmp = path + ".tmp";
    FILE* f = std::fopen(tmp.c_str(), "wb");
    if (!f) throw std::runtime_error("cannot create " + tmp);

    std::fwrite(CKPT_MAGIC, 1, 4, f);
    uint32_t ver = CKPT_VERSION;
    std::fwrite(&ver, sizeof(ver), 1, f);
    int32_t rows = data.rows, cols = data.cols;
    std::fwrite(&rows, sizeof(rows), 1, f);
    std::fwrite(&cols, sizeof(cols), 1, f);
    int64_t partial = data.partial;
    std::fwrite(&partial, sizeof(partial), 1, f);

    uint32_t n_done = static_cast<uint32_t>(data.done.size());
    std::fwrite(&n_done, sizeof(n_done), 1, f);

    // Profile is uint64_t — write directly.
    for (Profile prof : data.done) {
        std::fwrite(&prof, sizeof(prof), 1, f);
    }

    std::fflush(f);
#ifndef _WIN32
    fsync(fileno(f));
#endif
    std::fclose(f);

    // Atomic rename.
    if (std::rename(tmp.c_str(), path.c_str()) != 0) {
        std::remove(tmp.c_str());
        throw std::runtime_error("failed to rename checkpoint");
    }
}

std::optional<CheckpointData> load_checkpoint(const std::string& path) {
    FILE* f = std::fopen(path.c_str(), "rb");
    if (!f) return std::nullopt;

    char magic[4];
    if (std::fread(magic, 1, 4, f) != 4 ||
        std::memcmp(magic, CKPT_MAGIC, 4) != 0) {
        std::fclose(f);
        return std::nullopt;
    }

    uint32_t ver;
    std::fread(&ver, sizeof(ver), 1, f);
    if (ver != CKPT_VERSION) {
        std::fclose(f);
        return std::nullopt;
    }

    CheckpointData data;
    int32_t rows, cols;
    std::fread(&rows, sizeof(rows), 1, f);
    std::fread(&cols, sizeof(cols), 1, f);
    data.rows = rows;
    data.cols = cols;
    std::fread(&data.partial, sizeof(data.partial), 1, f);

    uint32_t n_done;
    std::fread(&n_done, sizeof(n_done), 1, f);
    for (uint32_t i = 0; i < n_done; i++) {
        Profile prof;
        std::fread(&prof, sizeof(prof), 1, f);
        data.done.insert(prof);
    }

    std::fclose(f);
    return data;
}

} // namespace knights_tour
