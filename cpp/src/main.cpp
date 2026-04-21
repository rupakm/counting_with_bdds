#include "knights_tour/compose.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

static void usage(const char* prog) {
    std::fprintf(stderr,
        "Usage: %s <bucket_file> [options]\n"
        "Options:\n"
        "  --workers N        Number of threads (0 = auto)\n"
        "  --checkpoint PATH  Checkpoint file path\n"
        "  --ckpt-interval S  Checkpoint interval in seconds (default 60)\n"
        "  --cache-size N     Per-thread LRU cache size (default 50000)\n"
        "  --verbose          Enable progress output\n",
        prog);
}

int main(int argc, char* argv[]) {
    if (argc < 2) {
        usage(argv[0]);
        return 1;
    }

    std::string bucket_path = argv[1];
    knights_tour::ComposeOptions opts;

    for (int i = 2; i < argc; i++) {
        if (std::strcmp(argv[i], "--workers") == 0 && i + 1 < argc) {
            opts.n_workers = std::atoi(argv[++i]);
        } else if (std::strcmp(argv[i], "--checkpoint") == 0 && i + 1 < argc) {
            opts.checkpoint_path = argv[++i];
        } else if (std::strcmp(argv[i], "--ckpt-interval") == 0 && i + 1 < argc) {
            opts.checkpoint_every_sec = std::atof(argv[++i]);
        } else if (std::strcmp(argv[i], "--cache-size") == 0 && i + 1 < argc) {
            opts.cache_max_entries = std::atoi(argv[++i]);
        } else if (std::strcmp(argv[i], "--verbose") == 0) {
            opts.verbose = true;
        } else {
            std::fprintf(stderr, "unknown option: %s\n", argv[i]);
            usage(argv[0]);
            return 1;
        }
    }

    try {
        int64_t result = knights_tour::compose_parallel(bucket_path, opts);
        std::printf("Total closed tours: %lld\n",
                    static_cast<long long>(result));
    } catch (const std::exception& e) {
        std::fprintf(stderr, "Error: %s\n", e.what());
        return 1;
    }

    return 0;
}
