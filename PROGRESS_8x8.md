# 8x8 Closed Knight's-Tour Count: Scaling Progress

This document captures the algorithmic and performance story for scaling
from 6x6 (=9,862, runs in seconds) to 8x8 (target 13,267,364,410,532
per OEIS A001230 a(4)).

## The decomposition

Horizontal midline split on an 8x8 board (rows 0-3 lower half `L`, rows
4-7 upper half `U`):

* 64 knight edges within each half (`L_edges`, `U_edges`).
* 40 knight edges crossing the midline (`crossings`).
* Each half has 16 "boundary" vertices (rows 2-3 in L, rows 4-5 in U)
  incident to crossings; the other 16 are "interior".

A closed tour is a Hamiltonian cycle on the 64-vertex knight's graph.
It decomposes uniquely into (half-tour on `L`) ∪ (crossings) ∪
(half-tour on `U`).

Each half-tour is a path cover of the half's 32 vertices with interior
vertices forced to degree 2 and boundary vertices taking degree 0, 1,
or 2. The key bookkeeping item is its **path structure** `P` — the
multiset of endpoint pairs (or singletons, for isolated boundary
vertices).

## Half-tour aggregation (one half)

`half_tours.half_tour_structures(...)` builds a Graphillion ZDD of
every valid half-tour and iterates it to produce
`Counter[path_structure -> count]`.

On 8x8:

* ZDD has **85,123,248** half-tours, built in 0.3 s.
* Iterating and aggregating yields **10,266,793** distinct path
  structures in ~28 minutes of pure-Python ZDD iteration.
* Horizontal reflection gives `upper = reflect(lower)` for free on
  even-row boards (see `reflection.py`).

The lower Counter is pickled to `_cache/half_lower_8x8.pkl` (≈ 400 MB)
by `cache_half.get_lower_counter` so subsequent runs skip the 28-min
aggregation.

## Profile bucketing

Each path structure is hashed into a **profile** — the tuple of
required crossing-degrees at each boundary vertex (0 = interior of a
half-path, 1 = endpoint of a non-trivial path, 2 = singleton). On
8x8:

| metric                   | value        |
|--------------------------|--------------|
| #profile buckets / half  | 716,176      |
| max bucket size          | 2,296        |
| sum-squared bucket sizes | 952,627,751  |

## Composition algebra

For each profile pair `(prof_L, prof_U)`, compose via (see DESIGN_8x8.md):

* **alpha-factorization**: collapse each C-path through V_singletons
  into a direct edge between its two `V_match` endpoints, giving a
  matching `alpha` on `V_match`.
* **pi_path-factorization**: inside each `(prof_L, prof_U, alpha)`
  triple, the contribution of `(beta_L, beta_U)` depends only on the
  induced matching `pi_path` on `V_match_U` that `alpha + beta_L`
  creates.

Triple-sum becomes:

    total = Σ_{prof_L} Σ_{prof_U} Σ_{pi}
              W(prof_L, prof_U, pi) · S(prof_U, pi)

where `W[pi]` aggregates `c_alpha · n_L` over (alpha, beta_L) with that
`pi_path`, and `S[pi]` aggregates `n_U` over beta_U such that
`(pi + beta_U)` is a single cycle on V_match_U. When `|V_match_U| ≤
12`, `S` is precomputed per prof_U bucket (cache in each worker); for
the few large-V_match_U profiles we fall back to a direct bitmask
single-cycle check (`compose_fast.single_cycle_fast`).

## Parallelization

`compose_v6.count_closed_tours_v6` dispatches one `_work_one_profile_L`
task per prof_L across `multiprocessing.Pool` workers. Fork start
method lets children share the parent's `bucket_L`/`bucket_U` dicts
via copy-on-write (via module-level globals, bypassing initargs
pickling).

## Current scale (8x8, serial vs parallel)

| stage                               | time       |
|-------------------------------------|------------|
| half aggregation (once)             | 28 min     |
| load pickle + reflect + bucket      | ~4 min     |
| compose v6 per-profile task (avg)   | ~70 ms     |
| compose on 8 cores (projected)      | ~18-22 hr  |

The long tail is concentrated in a few hundred profiles whose
`|V_match_U| >= 14` so the `S[pi]` precompute does not kick in.

## Validation

All composers (`v1`, `v4`, `v5`, `v6`) agree on the small cases that
the monolithic Graphillion Hamiltonian-cycle oracle can solve:

| board | count           |
|-------|-----------------|
| 4×4   | 0               |
| 5×5   | 0               |
| 6×6   | 9,862           |
| 4×8   | 0               |

## Session status

The pre-reboot compose reached 0.8% (5,441/716,176) before the
machine went down. The checkpoint infrastructure was not yet in
place, so that progress was not recoverable.

Since then:

* `checkpoint.py` — atomic (tmp + `os.replace`) save/load of
  `(done_prof_L_set, partial, meta)`.
* `compose_v6.count_closed_tours_v6` gained
  `checkpoint_path=` / `checkpoint_every_sec=` kwargs. On startup it
  filters `tasks` down to `all_tasks - done` and seeds `total` from
  the stored partial. Saves every 60 s by default.
* `scripts/run_8x8_resumable.py` — thin CLI wrapper passing the
  checkpoint through; exits with an OK/FAIL line.
* `scripts/run_8x8_cluster.sh` — idempotent bootstrap: creates a
  venv, `pip install`s graphillion, launches the resumable driver,
  tees to a log file. Rerunning resumes from the checkpoint.
* `scripts/CLUSTER_README.md` — deployment guide (rsync layout,
  nohup/systemd, expected output).

Worst-case compute loss from an abrupt kill is one checkpoint
interval (~60 s) out of a ~20 h run.

## Runtime estimate for v6

Based on the pre-reboot trace:

| checkpoint      | tasks/s | extrapolated total |
|-----------------|--------:|-------------------:|
| 641 @ 61 s      | 10.5    | ~19 h              |
| 5,185 @ 402 s   | 12.9    | ~15 h              |
| 5,441 @ 746 s   | 7.3     | ~27 h              |

Rate decays as heavier `|V_match_U| > 12` profiles (no `S[pi]`
precompute, must fall back to bitmask `single_cycle_fast`) start
landing. Realistic wall-clock on 8 fork workers is **24-30 h**;
fewer workers scale roughly linearly.

## Remaining work if not finished in this session

The algorithmic pipeline is complete and correct. Acceleration options
if the 20-hour runtime is unacceptable:

1. **Cython/ctypes** the hot inner loop (W population +
   single-cycle). Python interpreter overhead is the main cost; a
   C-level implementation should give 10-50x.
2. **Per-(prof_L,prof_U)-pair scheduler**: currently we parallelize
   over prof_L only, so the heaviest prof_L tasks serialize within a
   single worker. Splitting by profile-pair would help load balance.
3. **D4 symmetry of the square board**: 8-fold orbit reduction on
   path-structures, with fixed-point corrections, can cut both
   aggregation and compose by ~8x.
