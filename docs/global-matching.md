# Global Matching: Lexicographic MILP for Top 3

[← Back to README](../README.md) · [Documentation index](README.md)

**[▶ Try the interactive demo](https://omri1227.github.io/RooMe-Showcase/interactive/global-optimization/)** · [View implementation](../engineering-examples/global_optimization/optimizer.py) · [Illustrated case study (PDF, 14 pages)](case-studies/global-optimization.pdf)

<img src="../media/diagrams/global-optimization.webp" alt="Two graphs of 14 students and 10 apartments. Personal best lists crowd three apartments, and lists chosen together spread out." width="760">

Top 3 gives each eligible seeker up to three recommended apartments twice a day. Unlike the feed, it is not a per-user ranking. It is a **marketplace-wide allocation**: who is shown which apartment is decided for all seekers at once, using the [match scores](local-matching.md) as edge weights.

> Configured constants (candidate counts, capacity headroom, time budgets) are versioned and not published; they appear here symbolically.

## 1. Why a global problem

If each seeker independently received their own three best apartments:

- the few most attractive listings would appear in almost everyone's Top 3, and a household with one free room would be flooded with requests;
- many acceptable listings would never be recommended to anyone;
- seekers would compete for the same small set, and most of them would be disappointed.

Small example: three seekers all rank apartment **A** first, and A has one free room. Independent selection shows A to all three. A global allocation can still show A to a reasonable number of seekers. It then makes sure the second and third slots, and the first slot of any seeker who has few options, go to listings that are not already oversubscribed.

The goal is therefore stated as a ranked set of marketplace objectives: first **coverage** (as many seekers as possible get something), then **exposure** (as many listings as possible are shown), then **fairness** (no listing far beyond its share), and only then **quality** (the best matches within those limits).

## 2. Bipartite model

| Symbol | Meaning |
|---|---|
| `U` | eligible seekers: searching, onboarded, recently active, with at least one eligible apartment |
| `A` | apartments that appear in at least one eligible pair |
| `P ⊆ U × A` | eligible pairs, after the same [hard filters](local-matching.md#3-hard-filters-before-scoring) as the feed |
| `q[u,a]` | integer quality: the match score scaled to an integer |
| `rooms_a`, `R` | free rooms of apartment `a`; total free rooms |

### Demand, target and capacity

These are computed on the **full** graph `P`, before any pruning:

```
D       = Σ_u min(3, |P_u|)                       total recommendation demand
T_a     = D · rooms_a / R                         a's proportional share of the demand
cap_a   = min(|P_a|, max(1, ⌈γ · T_a⌉))           a's recommendation capacity (γ = headroom)
```

The capacity limits how often a listing is **recommended**, in proportion to its free rooms. It is not a reservation of rooms.

## 3. Variables and constraints

```
x[u,a] ∈ {0,1}            for (u,a) ∈ C ⊆ P       recommend a to u
y1[u], y2[u], y3[u] ∈ {0,1}                      u receives at least 1 / 2 / 3
z[a] ∈ {0,1}                                     a receives at least one recommendation

Σ_a x[u,a] = y1[u] + y2[u] + y3[u]       ∀u     count (≤ 3, no minimum)
y1[u] ≥ y2[u] ≥ y3[u]                    ∀u     ordering
ℓ_a = Σ_u x[u,a] ≤ cap_a                 ∀a     capacity
z[a] ≤ ℓ_a                               ∀a     a listing counts as covered only if used
```

- Variables exist only for eligible candidate pairs, so ineligible recommendations cannot be expressed and duplicates are impossible.
- The all-zero solution is feasible for L1, and each level's solution stays feasible for the next, so no stage can become infeasible.

## 4. The seven lexicographic levels

Every variable is a yes/no choice, so the model is a 0–1 integer program, a special case of a MILP. It has six goals and a final tie-break. The illustrated case study counts them that way.

| Level | Objective | Intent |
|---|---|---|
| **L1** | maximize Σ y1 | as many seekers as possible get at least one recommendation |
| **L2** | maximize Σ y2 | then as many as possible get a second |
| **L3** | maximize Σ y3 | then a third |
| **L4** | maximize Σ z | as many listings as possible are shown to someone (each counts equally) |
| **L5** | minimize Σ_a penalty(ℓ_a − T_a) | spread load fairly relative to each listing's proportional target |
| **L6** | maximize Σ q·x | best total match quality within all of the above |
| **L7** | minimize Σ h·x | deterministic tie-break |

After each level is solved, its optimal value is added as a constraint (`Σ y1 = L1*`, and so on), and the next level optimizes over what remains.

**Why lexicographic instead of a weighted sum.** A weighted sum such as `α·coverage + β·quality` needs weights tuned so that one extra covered seeker always outweighs any gain in quality. Those weights are brittle, and they change meaning as the market grows. A lexicographic order states the priority directly, and each level is a clean integer objective.

### L5: a convex fairness penalty, encoded exactly

`penalty` is convex and piecewise linear in the excess load above `T_a`. The first `rooms_a` recommendations above target each cost 1, the next `rooms_a` cost 2, and so on, so going further over target is increasingly expensive. Because loads are integers, the penalty is encoded with ordered unit binaries:

```
w[a,k] = 1  ⇔  ℓ_a ≥ k,      Σ_k w[a,k] = ℓ_a,      w[a,k] ≥ w[a,k+1]
L5 objective = Σ_a Σ_k cost[a,k] · w[a,k]
```

`cost[a,k]` is the marginal penalty of the *k*-th recommendation. Scaled by `R`, these costs are integers, because `T_a` is a multiple of `1/R`. They never decrease, because the penalty is convex. Every level objective is therefore integral and can be fixed exactly. An equivalent continuous-band formulation was tried first, but the solver rarely proved L5–L7 optimal with it.

### L7: deterministic, slot-rotating tie-break

`h[u,a]` is derived from a cryptographic hash of the slot and the pair. Identical inputs in the same slot produce the same snapshot, unless a wall-clock limit is reached first. Exact ties can resolve differently in the next slot, so listings with low ids are not permanently favored.

## 5. Candidate pruning that provably keeps coverage

The full graph can be dense. Each seeker's candidate set `C_u` is the union of:

1. **Top-K:** the `K` highest-quality eligible apartments, with ties broken by id;
2. **Spread:** up to `M` further apartments whose demand among *other* seekers' top-K lists is still below their capacity, which gives under-exposed listings a way in;
3. **Coverage augmentation:** every pair of a **maximum b-matching** on the *full* graph `P`, with seeker capacity 1 and apartment capacity `cap_a`.

**Claim.** The optimum of L1 over `C` equals the optimum of L1 over `P`.

**Reason.** L1 counts seekers who receive at least one recommendation under the apartment capacities. That is exactly the size of a maximum b-matching in which each seeker has capacity 1. Such a matching on `P` is included in `C` (step 3), and capacities are computed on `P` (§2), so the same matching is feasible in the pruned model.

This guarantee covers L1 only. Later levels optimize over `C` and are not claimed to equal their full-graph optimum.

**The b-matching algorithm.** It starts with a greedy assignment, in which each seeker in id order takes their highest-quality apartment that still has capacity. It then searches from every unmatched seeker, using BFS, for an augmenting path through apartments and their current holders. This is equivalent to Ford–Fulkerson on a flow network in which seekers have capacity 1 and apartments have capacity `cap_a`. The worst case is O(|U| · |P|). It is deterministic, because seekers, apartments and holders are visited in sorted order. Tests compare its size with a brute-force maximum on random small graphs.

## 6. Solving

| Aspect | Decision |
|---|---|
| Solver | PuLP model, solved with CBC (open source, bundled), single thread, fixed seed, deterministic build order. The model builder does not depend on the solver, so HiGHS could be substituted. |
| Warm starts | Each level starts from the previous level's solution, which is always feasible under the new constraints. |
| Budgets | a per-level wall-clock limit and an authoritative total limit; before each level, `limit = min(per-level, total − elapsed)`. |
| Node limit | Each level has a node limit, so an unproven incumbent normally depends on the inputs, not on machine speed. The wall-clock limits remain as a safety net. |
| Robustness | The solver process is run and monitored by the backend. It is killed if it overruns its limit, killed and retried if it stalls without CPU progress, and warm-start files are handled for cross-platform paths. |

### Complexity

Integer programming is NP-hard in general, and this formulation is no exception. Tractability comes from controlling the size: there are at most `|U|·(K + M + 1)` pair variables, plus `3|U|` coverage, `|A|` exposure and `Σ_a cap_a` fairness-unit variables. Building the model is linear in that size. Solve time is bounded by the budgets, not by a polynomial guarantee, which is why every run reports its quality honestly.

### Status reporting and fallback

| Per level | Meaning |
|---|---|
| `OPTIMAL` | proven optimal; the value is fixed exactly |
| `FEASIBLE_NONOPTIMAL` | stopped by a limit with a valid incumbent, which is fixed, and later levels optimize relative to it |
| `SKIPPED` | no budget left; the latest valid solution is kept |
| `ERROR` | no usable result; at L1 this triggers the fallback, and at later levels the previous level's solution is kept |

Each run reports `OPTIMAL`, `FEASIBLE_NONOPTIMAL` or `FALLBACK`. The **fallback** is a deterministic greedy allocation over the same candidates and capacities: in three rounds, seekers with the fewest options pick first. It never violates eligibility, capacity, uniqueness or the three-item limit, and it is validated before publication. If even the fallback fails, the run is marked failed and the previous snapshot stays current.

## 7. Verification

- **Brute force:** on random small markets, an exhaustive search over all feasible assignments produces the lexicographic vector (L1, L2, L3, L4, L5, L6). The MILP must match it exactly and report `OPTIMAL`.
- **Behavioral tests:** coverage before depth, second items only after the maximum number of first items, listing coverage after the seeker levels, fairness in proportion to rooms, capacity that is independent of pruning, and hash-based tie-breaking.
- **Failure paths:** global budget exhaustion, a timeout with no solver incumbent, an error after L1, the fallback, an invalid fallback, a stalled solver and the watchdog.
- **Exact penalty:** the marginal-cost encoding reproduces the band penalty exactly, checked in rational arithmetic.

## 8. Snapshots and what the user sees

<img src="../media/screenshots/03-top-3.webp" alt="Top 3 screen with three ranked apartments" width="300">

- The worker runs Top 3 at 00:00 and 12:00 Israel time. It builds the market inside one read transaction for a consistent view, solves outside any database transaction, and publishes the snapshot atomically. A per-slot job record prevents a slot from running twice.
- Each run stores its configuration and scoring versions, counts (seekers, apartments, eligible and candidate pairs, demand), per-level status, objective and runtime, and the pruning diagnostics.
- **In the app:** the Top 3 tab shows up to three apartments, ordered by match score, each with *Interested* and *Not interested* actions. Those actions feed the [learning pipeline](personalized-learning.md).
- **At read time,** an entry is shown only while the pair is still eligible and the seeker is still searching. Entries can disappear between runs, for example when a room is taken, but the snapshot is never refilled or rewritten mid-slot.

## 9. Scope and limitations

- **Recommendations, not room allocation.** The optimizer decides what each seeker is *shown*. Applications, owner decisions and leases are handled separately and are not constrained by the optimizer.
- Not every seeker receives three items, or any. Eligibility structure can leave some seekers with nothing, and L1 finds the maximum number that can be served.
- Not every run is proven optimal. The stored status records which runs are.
- L6 adds scores across seekers, which treats a point as worth the same for everyone. That is a modeling assumption, because each seeker's score uses their own importance weights. It applies only after coverage and fairness are fixed. Normalizing per seeker, or improving the worst-off seeker first, are alternatives.
- Coverage levels maximize *how many* seekers are served. They don't protect a particular seeker: some receive a weaker list than their personal best three.
- Top 3 uses no exploration and no reciprocity term. It allocates on match scores only.
- The guarantee from pruning applies to L1 only (§5).
