# Scaling to 8x8: algorithmic design

## Current state

Profile-bucketed pair-iteration composer runs 6x6 in ~50s. On 8x8 the naive
extrapolation is 10^13 or more pair checks, infeasible.

The existing bottleneck (6x6 profile) is `enumerate_crossing_subsets` being
invoked per profile-pair, often returning empty (2078^2 ≈ 4.3M prof-pairs,
only ~30k meaningful).

## Reformulation: the 3-matching view

Split the 8x8 board into lower/upper 4-row halves L, U.

For a path structure P (a half-tour path cover), each boundary vertex has
exactly one of three roles:

* req[v] = 0   : interior of a half-path (not in P)
* req[v] = 1   : an endpoint of a non-trivial path (appears in one pair)
* req[v] = 2   : trivial singleton (appears as (v,))

Let `profile(P)` = tuple of req[v] over boundary vertices in canonical order.

For a crossing subset C (given fixed (P_L, P_U)):

* C has required degree req[v] at each boundary vertex.
* C alone is a subgraph of the bipartite crossings graph, forming paths
  and cycles.
* At each req=1 vertex: deg_C = 1 => it's a C-path endpoint.
* At each req=2 vertex: deg_C = 2 => it's a C-path interior (or on a
  C-cycle; we'll exclude cycles below).
* At each req=0 vertex: deg_C = 0 => absent from C.

Contract each C-path to a single edge between its two req=1 endpoints.
This gives a matching `alpha(C)` on

    V_match := {v in boundary : req[v] = 1}.

Key claim:

> (super_L ∪ super_U ∪ C) forms a single cycle on V_active
>   iff  C has no pure-V_singleton cycle
>   AND  (beta_L ∪ beta_U ∪ alpha(C)) is a Hamiltonian cycle on V_match
>
> where beta_L = super_L viewed as matching on V_match_L, similarly beta_U.

After contraction, V_match has **two perfect matchings**: alpha (from
crossings via singleton-contraction) and beta = beta_L ⊔ beta_U (from
half-tour super-edges). Their union is 2-regular; we need single cycle.

## Composition factorization

For each profile pair (prof_L, prof_U):

1. Enumerate all valid crossings C (no pure-singleton cycle, required
   degrees). Tabulate alpha counts:

       c_alpha[prof_L, prof_U, alpha]  =  # C's inducing alpha(C) = alpha.

2. Enumerate (beta_L, beta_U) matching pairs realised by half-tours:

       h_L(prof_L, beta_L)  = count of L-half-tours with that (prof, matching).
       h_U(prof_U, beta_U)  = likewise for U.

3. Contribute to total:

       sum_{alpha} sum_{beta_L, beta_U}
         h_L(prof_L, beta_L) * h_U(prof_U, beta_U) * c_alpha[..., alpha]
         * [beta_L ⊔ beta_U ⊔ alpha  is a single cycle on V_match].

The inner triple-sum cost is |B_L(prof_L)| × |B_U(prof_U)| × |A(prof_L,
prof_U)| × O(|V_match|). Where |A| is the number of distinct alphas; for
typical profiles it should be MUCH smaller than the number of crossings
subsets.

The split isolates the expensive subpieces:

* Aggregating half-tours into (prof, beta) counters is done once per half.
* Enumerating (C, alpha) is done once per profile-pair.
* The triple-loop single-cycle check is parallelizable per profile-pair.

## Symmetry reduction

The 8x8 board has dihedral group D_4 (8 symmetries). Horizontal
reflection r -> 7-r maps lower half to upper half, so:

* count_L(P) = count_U(reflect(P)).

We can compute only half the half-tour tables.

Further symmetries (vertical flip, 180 rotation, diagonal reflections)
commute with the horizontal split, so the total compose can be done on a
fundamental domain of profile pairs. This gives an additional factor
~4 saving at most.

## Parallelism

The outer loop is over (prof_L, prof_U) profile-pair buckets. Each bucket
is independent. Distribute buckets across cores / cluster nodes, then sum
results.

## Scale estimate

Based on empirical 8x8 half-tour aggregation:

* ~85M half-tours per half (ZDD)
* Distinct (prof, beta) entries per half: ~5-15M (measurement in progress)
* Profile buckets per half: ~10^4 (estimate)
* Typical bucket size: ~10^3 entries, worst case ~10^5
* Per-profile-pair alpha counts: ~10^2 distinct alphas (estimate)

Per profile-pair cost (worst case): 10^5 × 10^5 × 10^2 = 10^12 ops.
Across all profile-pairs: sum-squared of bucket sizes × alpha counts.
Distributed on a cluster of 100 cores, this is hours to a day.

## Phased implementation

1. **Faster aggregator**: Replace Graphillion ZDD iteration (85M Python
   loop iters) with a direct Python frontier DP or Cython path-structure
   compute. Target: aggregate one 8x8 half in < 5 minutes.

2. **Refactor compose to enumerate crossings once per profile-pair, via
   Graphillion ZDD on crossings universe**. Bucket C's by induced
   (prof_L, prof_U) and by alpha.

3. **Implement alpha-factorization**: split the triple-sum so the inner
   single-cycle check is done per (beta_L, beta_U, alpha) triple, not per
   (beta_L, beta_U, C).

4. **Parallelize compose** via multiprocessing over profile-pair buckets.

5. **Add symmetry reduction** if needed.

6. **Validate every step against 6x6 = 9862** and the monolithic oracle.
