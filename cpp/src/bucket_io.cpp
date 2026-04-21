#include "knights_tour/bucket_io.h"

#include <cstdio>
#include <cstring>
#include <stdexcept>

namespace knights_tour {

static const char MAGIC[] = "KTBK";
static const uint32_t VERSION = 1;

static void write_u32(FILE* f, uint32_t v) {
    std::fwrite(&v, sizeof(v), 1, f);
}
static void write_u8(FILE* f, uint8_t v) {
    std::fwrite(&v, sizeof(v), 1, f);
}
static void write_i64(FILE* f, int64_t v) {
    std::fwrite(&v, sizeof(v), 1, f);
}
static uint32_t read_u32(FILE* f) {
    uint32_t v;
    if (std::fread(&v, sizeof(v), 1, f) != 1)
        throw std::runtime_error("unexpected EOF reading u32");
    return v;
}
static uint8_t read_u8(FILE* f) {
    uint8_t v;
    if (std::fread(&v, sizeof(v), 1, f) != 1)
        throw std::runtime_error("unexpected EOF reading u8");
    return v;
}
static int64_t read_i64(FILE* f) {
    int64_t v;
    if (std::fread(&v, sizeof(v), 1, f) != 1)
        throw std::runtime_error("unexpected EOF reading i64");
    return v;
}

static void write_bucket(FILE* f, const Bucket& bucket, int n_boundary) {
    write_u32(f, static_cast<uint32_t>(bucket.size()));
    for (auto& [prof, entries] : bucket) {
        // Unpack profile to individual bytes for on-disk format.
        uint8_t deg[32];
        unpack_profile(prof, deg, n_boundary);
        for (int i = 0; i < n_boundary; i++) {
            write_u8(f, deg[i]);
        }
        write_u32(f, static_cast<uint32_t>(entries.size()));
        for (auto& entry : entries) {
            write_u8(f, static_cast<uint8_t>(entry.matching.size()));
            for (int j = 0; j < entry.matching.size(); j++) {
                auto [u, v] = entry.matching[j];
                write_u8(f, u);
                write_u8(f, v);
            }
            write_i64(f, entry.count);
        }
    }
}

static Bucket read_bucket(FILE* f, int n_boundary) {
    Bucket bucket;
    uint32_t n_profiles = read_u32(f);
    for (uint32_t p = 0; p < n_profiles; p++) {
        uint8_t deg[32];
        for (int i = 0; i < n_boundary; i++) {
            deg[i] = read_u8(f);
        }
        Profile prof = pack_profile(deg, n_boundary);

        uint32_t n_entries = read_u32(f);
        std::vector<BucketEntry> entries(n_entries);
        for (uint32_t e = 0; e < n_entries; e++) {
            uint8_t n_edges = read_u8(f);
            for (uint8_t j = 0; j < n_edges; j++) {
                uint8_t u = read_u8(f);
                uint8_t v = read_u8(f);
                entries[e].matching.push(u, v);
            }
            entries[e].count = read_i64(f);
        }
        bucket[prof] = std::move(entries);
    }
    return bucket;
}

BucketFile read_bucket_file(const std::string& path) {
    FILE* f = std::fopen(path.c_str(), "rb");
    if (!f) throw std::runtime_error("cannot open " + path);

    char magic[4];
    if (std::fread(magic, 1, 4, f) != 4 || std::memcmp(magic, MAGIC, 4) != 0) {
        std::fclose(f);
        throw std::runtime_error("invalid magic in " + path);
    }

    uint32_t version = read_u32(f);
    if (version != VERSION) {
        std::fclose(f);
        throw std::runtime_error("unsupported version in " + path);
    }

    BucketFile data;
    data.rows = static_cast<int>(read_u32(f));
    data.cols = static_cast<int>(read_u32(f));

    uint32_t n_bL = read_u32(f);
    data.boundary_L.resize(n_bL);
    for (uint32_t i = 0; i < n_bL; i++) data.boundary_L[i] = read_u8(f);

    uint32_t n_bU = read_u32(f);
    data.boundary_U.resize(n_bU);
    for (uint32_t i = 0; i < n_bU; i++) data.boundary_U[i] = read_u8(f);

    uint32_t n_cross = read_u32(f);
    data.crossings.resize(n_cross);
    for (uint32_t i = 0; i < n_cross; i++) {
        uint8_t u = read_u8(f);
        uint8_t v = read_u8(f);
        data.crossings[i] = {u, v};
    }

    data.bucket_L = read_bucket(f, static_cast<int>(n_bL));
    data.bucket_U = read_bucket(f, static_cast<int>(n_bU));

    std::fclose(f);
    return data;
}

void write_bucket_file(const std::string& path, const BucketFile& data) {
    FILE* f = std::fopen(path.c_str(), "wb");
    if (!f) throw std::runtime_error("cannot create " + path);

    std::fwrite(MAGIC, 1, 4, f);
    write_u32(f, VERSION);
    write_u32(f, static_cast<uint32_t>(data.rows));
    write_u32(f, static_cast<uint32_t>(data.cols));

    write_u32(f, static_cast<uint32_t>(data.boundary_L.size()));
    for (auto v : data.boundary_L) write_u8(f, v);

    write_u32(f, static_cast<uint32_t>(data.boundary_U.size()));
    for (auto v : data.boundary_U) write_u8(f, v);

    write_u32(f, static_cast<uint32_t>(data.crossings.size()));
    for (auto [u, v] : data.crossings) {
        write_u8(f, u);
        write_u8(f, v);
    }

    write_bucket(f, data.bucket_L,
                 static_cast<int>(data.boundary_L.size()));
    write_bucket(f, data.bucket_U,
                 static_cast<int>(data.boundary_U.size()));

    std::fclose(f);
}

} // namespace knights_tour
