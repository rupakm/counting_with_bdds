# Execution Plan: Linux-Focused C/C++ Migration

## Goal
Reduce end-to-end runtime for 8x8 closed knight's-tour counting on Linux clusters by moving Python hot paths to C/C++ while preserving correctness and resumability.

## Scope
- Keep Python driver/orchestration/checkpoint flow.
- Move compute kernels to C++ (via `pybind11` first).
- Tune and validate on target Linux cluster hardware.

## Phase 0: Baseline on Linux
1. Pin one cluster node type and one worker count for A/B comparability.
2. Record per-stage times:
   - half-tour aggregation
   - counter load/bucketing
   - compose
3. Record memory (RSS peak) and throughput (profiles/sec).
4. Run current `compose_v6` with cache knobs:
   - `PROF_U_CACHE_MAX_ENTRIES`
   - `PROF_U_CACHE_CACHE_FALLBACK`
5. Save baseline logs/artifacts.

Exit criteria:
- Stable baseline numbers collected from at least 2 repeated runs.

## Phase 1: Kernel A (Half-Tour Aggregation) in C++
1. Replace Python loop over ZDD solutions for half aggregation:
   - current hotspot: `half_tours.half_tour_structures()`.
2. Implement path-structure extraction and counting in C++.
3. Return equivalent structure/count mapping to Python.
4. Preserve existing cache behavior and downstream interfaces.

Validation:
1. Exact equality of counter outputs vs Python on small boards.
2. Reproduce known counts (`4x4`, `5x5`, `6x6`, `4x8`).

Exit criteria:
- Kernel A functionally equivalent and faster on Linux.

## Phase 2: Kernel B (Compose Hot Loop) in C++
1. Move `_work_one_profile_L` compute core from `compose_v6.py` into C++:
   - alpha tabulation path
   - W/S accumulation
   - cycle checks
2. Keep Python multiprocessing/checkpoint control flow.
3. Use coarse-grained binding calls to minimize Python<->C++ overhead.

Validation:
1. Per-profile parity against Python reference on sampled profiles.
2. Full 6x6 exact match.
3. Deterministic behavior with checkpoint resume.

Exit criteria:
- Kernel B replaces Python hot loop with no correctness regressions.

## Phase 3: Data Format Hardening
1. Define versioned binary format for large counters/buckets.
2. Avoid Python pickle bottlenecks where practical.
3. Include metadata for compatibility checks (board size, method version).

Exit criteria:
- Fast load/store path with backward-compatible metadata validation.

## Phase 4: Cluster Rollout
1. Build/package C++ extension for Linux cluster environment.
2. Run staged job sizes:
   - small correctness run
   - partial 8x8
   - full 8x8 production run
3. Compare wall-clock and memory against baseline.

Exit criteria:
- Production run is faster and stable on Linux with checkpoint/restart support.

## Implementation Notes
1. Prefer `pybind11` first for incremental migration and lower integration risk.
2. Maintain Python reference path as a correctness oracle during migration.
3. Keep tests for all known exact-count boards in CI.
4. Add explicit perf regression checks for Linux in a benchmark script.

## Immediate Next Session Checklist
1. Add Linux timing/RSS instrumentation wrapper for current pipeline.
2. Collect baseline with 2-3 cache-setting variants.
3. Start Kernel A prototype with parity test harness.
