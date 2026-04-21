#include "knights_tour/compose.h"

#include "knights_tour/bucket_io.h"
#include "knights_tour/checkpoint.h"
#include "knights_tour/compose_kernel.h"
#include "knights_tour/crossing_enum.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <mutex>
#include <set>
#include <vector>

#ifdef _OPENMP
#include <omp.h>
#endif

namespace knights_tour {

int64_t compose_parallel(
    const std::string& bucket_file_path,
    const ComposeOptions& opts) {

    if (opts.verbose) {
        std::printf("  loading buckets from %s ...\n", bucket_file_path.c_str());
        std::fflush(stdout);
    }

    BucketFile bf = read_bucket_file(bucket_file_path);

    if (opts.verbose) {
        std::printf("  board %dx%d  bucket_L=%zu  bucket_U=%zu  crossings=%zu\n",
                    bf.rows, bf.cols, bf.bucket_L.size(), bf.bucket_U.size(),
                    bf.crossings.size());
        std::fflush(stdout);
    }

    return compose_parallel(
        bf.bucket_L, bf.bucket_U,
        bf.boundary_L, bf.boundary_U, bf.crossings,
        bf.rows, bf.cols, opts);
}

int64_t compose_parallel(
    const Bucket& bucket_L,
    const Bucket& bucket_U,
    const std::vector<Vertex>& boundary_L,
    const std::vector<Vertex>& boundary_U,
    const std::vector<Edge>& crossings,
    int rows, int cols,
    const ComposeOptions& opts) {

    std::vector<Vertex> b_L_sorted(boundary_L);
    std::vector<Vertex> b_U_sorted(boundary_U);
    std::sort(b_L_sorted.begin(), b_L_sorted.end());
    std::sort(b_U_sorted.begin(), b_U_sorted.end());

    auto norm_crossings = normalize_crossings(crossings, b_L_sorted, b_U_sorted);
    int max_vertex = rows * cols - 1;

    // Collect all prof_L tasks.
    std::vector<Profile> all_tasks;
    all_tasks.reserve(bucket_L.size());
    for (auto& [prof, _] : bucket_L) {
        all_tasks.push_back(prof);
    }

    int n_workers = opts.n_workers;
    if (n_workers <= 0) {
#ifdef _OPENMP
        n_workers = omp_get_max_threads();
#else
        n_workers = 1;
#endif
    }

    // Load checkpoint.
    std::set<Profile> done;
    int64_t total = 0;

    if (!opts.checkpoint_path.empty()) {
        auto ckpt = load_checkpoint(opts.checkpoint_path);
        if (ckpt) {
            if (ckpt->rows != rows || ckpt->cols != cols) {
                throw std::runtime_error(
                    "checkpoint is for different board size");
            }
            done = std::move(ckpt->done);
            total = ckpt->partial;
            if (opts.verbose) {
                std::printf("  resuming: done=%zu/%zu  partial=%lld\n",
                            done.size(), all_tasks.size(),
                            static_cast<long long>(total));
                std::fflush(stdout);
            }
        }
    }

    // Filter tasks.
    std::vector<Profile> tasks;
    tasks.reserve(all_tasks.size());
    for (auto& t : all_tasks) {
        if (done.find(t) == done.end()) tasks.push_back(t);
    }

    if (opts.verbose) {
        std::printf("  compose: %zu tasks (of %zu), workers=%d\n",
                    tasks.size(), all_tasks.size(), n_workers);
        std::fflush(stdout);
    }

    if (tasks.empty()) return total;

    auto t0 = std::chrono::steady_clock::now();

    // Checkpointing state.
    std::mutex ckpt_mutex;
    auto last_ckpt = std::chrono::steady_clock::now();

    auto maybe_checkpoint = [&](bool force = false) {
        if (opts.checkpoint_path.empty()) return;
        auto now = std::chrono::steady_clock::now();
        double elapsed = std::chrono::duration<double>(now - last_ckpt).count();
        if (!force && elapsed < opts.checkpoint_every_sec) return;
        CheckpointData cd;
        cd.done = done;
        cd.partial = total;
        cd.rows = rows;
        cd.cols = cols;
        save_checkpoint(opts.checkpoint_path, cd);
        last_ckpt = now;
    };

    std::atomic<int> n_done_this_run{0};
    int n_tasks = static_cast<int>(tasks.size());

#ifdef _OPENMP
    omp_set_num_threads(n_workers);
#endif

    #pragma omp parallel
    {
        ProfUCache thread_cache(opts.cache_max_entries);

        #pragma omp for schedule(dynamic)
        for (int i = 0; i < n_tasks; i++) {
            int64_t partial = work_one_profile_L(
                tasks[i], bucket_L, bucket_U,
                b_L_sorted, b_U_sorted, norm_crossings,
                max_vertex, thread_cache);

            {
                std::lock_guard<std::mutex> lock(ckpt_mutex);
                total += partial;
                done.insert(tasks[i]);
                maybe_checkpoint();
            }

            int completed = n_done_this_run.fetch_add(1) + 1;
            if (opts.verbose && (completed % std::max(1, n_tasks / 200) == 0)) {
                auto now = std::chrono::steady_clock::now();
                double dt = std::chrono::duration<double>(now - t0).count();
                double frac = static_cast<double>(completed) / n_tasks;
                double eta = dt / frac - dt;
                #pragma omp critical(print)
                {
                    std::printf("    [%d/%d] (%.1f%%) elapsed=%.0fs eta=%.0fs partial=%lld\n",
                                completed, n_tasks, frac * 100.0, dt, eta,
                                static_cast<long long>(total));
                    std::fflush(stdout);
                }
            }
        }
    }

    // Final checkpoint.
    {
        std::lock_guard<std::mutex> lock(ckpt_mutex);
        maybe_checkpoint(true);
    }

    return total;
}

} // namespace knights_tour
