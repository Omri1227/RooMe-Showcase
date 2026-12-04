# Algorithms

This document expands the four algorithmic components summarized in the [README](../README.md). It describes structure and reasoning; the configured weights, curves and thresholds are not published.

The four components are deliberately separate:

| Component | Question it answers | Runs |
|---|---|---|
| [Local scoring](#1-local-matching-weighted-compatibility-scoring) | How well does one seeker fit one apartment? | On request |
| [Social graph](#2-social-graph-hop-layered-dynamic-programming) | How is this seeker connected to the current roommates? | On request, cached per graph version |
| [Global MILP](#3-global-matching-lexicographic-milp) | Which apartments should each seeker be recommended, given everyone else? | Every 12 hours, background worker |
| [Learning](#4-learning-from-user-behavior) | Do observed choices justify adjusting the scores? | Nightly and weekly, background worker; currently no influence on rankings |

Local scoring and the social bonus produce the **match score**. The MILP *consumes* match scores; it does not compute compatibility. The learning layer is built to adjust the score inside a controlled rollout and is currently at the stage where it has no effect.

<!-- Phase 2: algorithm slide 1 -->
## 1. Local matching: weighted compatibility scoring

### Eligibility before scoring

Hard filters run first and are not part of the score. They cover listing type, group size, the seeker's own age and year tolerances, maximum walking distance, a price cutoff relative to budget, and the household's admission policies for smokers, pets and gender. A pair that fails a filter is not ranked. The scoring engine also refuses to score such a pair itself, whoever calls it, so the rules cannot be bypassed by a new caller.

### The score

For each criterion *k* (rent, age gap, study-year gap, cleanliness, walking distance, smoking, social habits, general atmosphere, gender, pets, relationship status):

```
m_k ∈ [0, 1]   match on criterion k, from a fixed curve
w_k            base weight (the weights sum to 100)
r_k            the seeker's personal importance multiplier
a_k ∈ {0, 1}   1 if the criterion can be computed from real data

score = 100 · Σ_k a_k · w_k · r_k · m_k  /  Σ_k a_k · w_k · r_k
```

Design choices:

- **Fixed curves, personal weights.** Each `m_k` is a function of the data alone: the price ratio, the walking minutes, the level gap. A seeker's importance scales `r_k`, never the curve. This keeps "how good is this apartment on criterion *k*" separate from "how much do I care about *k*".
- **Saturating importance where a filter already guarantees the match.** For age and study year, the user's importance also tightens the corresponding hard filter. Once the filter guarantees a perfect match, raising the weight further would add the same constant to every visible apartment and dilute the other criteria, so these multipliers stop rising at the base weight.
- **Comparisons against a household.** Age and year gaps are averaged over every combination of the seeker's group (a seeker can search with friends) and the current roommates with known values. Gender and relationship-status preferences use the fraction of roommates who match.
- **Two-sided criteria.** Smoking, pets and gender multiply a seeker-side factor by a household-side factor. When the household side fails, the multiplier is floored so the seeker's low importance cannot hide the mismatch.
- **Group pricing.** For a group of *N*, the relevant price is the mean of the *N* cheapest available rooms, compared with the per-person budget.

### Missing data

A criterion that cannot be computed from real data (an unknown walking time, roommates who left their year blank) gets `a_k = 0` and leaves both numerator and denominator. There is no penalty, no free credit and no neutral value substituted. A criterion that can be computed uses only the valid observations. If fewer than two criteria are available, the pair is still ranked but no percentage is displayed, because a score built from a single criterion would be misleading.

The same availability mask is used everywhere: in the engine, the stored feature snapshot, the explanations, the learned models and the training data.

### Reproducibility and explanation

Every served item stores an immutable feature snapshot, and the engine reproduces the deterministic score from that snapshot exactly. The client shows a per-criterion breakdown. Scoring configurations are versioned, and the version in force is recorded with every impression. Reference examples are reproduced exactly by unit tests.

### Limitations

The base weights and curves are product decisions, not learned values. They encode a reasonable prior that the learning layer (§4) is designed to test against behavior. Scores compare apartments for one seeker; they are not calibrated probabilities.

<!-- Phase 2: algorithm slide 2 -->
## 2. Social graph: hop-layered dynamic programming

### Graph

- **Vertices:** onboarded users.
- **Edges:** undirected, at most one per pair, carrying the set of relations between the two users: an accepted friendship, a full academic match (same institution, degree and year), or the same hometown. A combined relation is one edge and one hop.
- **Strength:** each relation set has a direct strength *b(e)*. A path *e₁…e_h* has strength

```
strength(path) = (b(e₁) · … · b(e_h))^(1/h) · decay(h),    h ≤ 3
```

the geometric mean of its edges times a decay factor that decreases with length. The result is a bounded bonus that is added to the match score. With no path of three edges or fewer, the bonus is zero.

### Best-path search

For a source seeker *s*, the search finds the strongest *simple* path of at most three edges to any current roommate of an apartment. Ties are broken by fewer hops, then by lower total edge weight.

```
layer[1][v] = best 1-edge path s → v
layer[2][v] = best over u of  layer[1][u] + (u, v),  excluding walks through s
layer[3][v] = best over u of  layer[2][u] + (u, v),  excluding walks through s and repeated vertices
answer      = compare layer[1..3][target] by (strength, −hops, −weight)
```

- **Why the layered recurrence is exact.** Within a fixed length *h*, paths are ordered by the product of edge strengths, then by lower weight. Both orderings are preserved when an edge is appended, so the best *h*-edge path to *v* extends a best (*h*−1)-edge path to some neighbor.
- **Keeping paths simple.** A three-edge walk `s → v → b → v` would revisit its target. Layer 2 keeps the best *and* second-best first hop for each vertex, so the best valid alternative is always available when the best one must be excluded.
- **Comparing across lengths.** The geometric mean depends on *h*, so a single additive relaxation like classic Bellman–Ford does not apply. Each layer is solved separately and the layers are compared at the end. Strengths are compared exactly through rational powers rather than floating point, so ties are true ties.
- **Display.** When several paths tie exactly, the one shown is chosen uniformly among them. The choice affects only the display, never the score.

### Why bounded search

Without a length limit, finding the strongest simple path is a longest-path-type problem. Three hops also matches the product reality: a friend of a friend of a friend is about as far as an introduction is still meaningful. The bound makes the search exact, small and easy to verify. The implementation is tested against brute-force enumeration of all simple paths, and mutation tests confirm that removing the exclusion logic breaks those tests.

### Caching

The graph is built in memory and cached under a database-stored version counter. Every write that changes the graph (accepting a friendship, unfriending, editing the institution, degree, year or hometown) increments the counter in the same transaction. A reader rebuilds the graph only when the version it sees differs from the cached one, so the graph is always consistent with the rest of the request. Single-source results are memoized per version.

### Limitations

Large hometown groups form dense cliques, and the cost of the second layer grows with neighbor degrees. This is fine at the current scale and was identified for measurement as the user base grows. Relations are binary facts from profiles and friendships; there is no learned tie strength.

<!-- Phase 2: algorithm slide 3 -->
## 3. Global matching: lexicographic MILP

### Why a global problem

Independent per-seeker ranking answers "what are my best apartments?". Top 3 answers a different question: "given everyone currently searching, which three apartments should each person be shown?". Ranked independently, a few attractive listings would appear in nearly every list. Allocation trades a little individual quality for coverage, fair exposure and realistic demand per listing.

### Sets and capacities

- `U`: active seekers with at least one eligible pair. `A`: apartments in at least one eligible pair. `P ⊆ U × A`: eligible pairs, using the same hard filters as the feed.
- Demand `D = Σ_u min(3, |P_u|)`. Listing *a* has `rooms_a` free rooms out of `R` in total.
- Proportional target `T_a = D · rooms_a / R`; capacity `cap_a = min(|P_a|, max(1, ⌈γ · T_a⌉))` with a headroom factor γ.
- Quality `q[u,a]`: the integer-scaled match score.

### Variables and constraints

```
x[u,a] ∈ {0,1}        (u,a) ∈ C ⊆ P      recommend a to u
y1[u] ≥ y2[u] ≥ y3[u]  ∈ {0,1}           u receives at least 1 / 2 / 3
z[a] ∈ {0,1}                             a receives at least one

Σ_a x[u,a] = y1[u] + y2[u] + y3[u]       for every u    (at most 3, no minimum)
Σ_u x[u,a] ≤ cap_a                       for every a
z[a] ≤ Σ_u x[u,a]                        for every a
```

One variable per eligible pair rules out duplicates. The all-zero assignment is always feasible.

### Lexicographic objective

| Level | Objective |
|---|---|
| L1–L3 | maximize Σ y1, then Σ y2, then Σ y3 |
| L4 | maximize Σ z (listing coverage; every listing counts equally) |
| L5 | minimize a convex piecewise-linear penalty on load above `T_a` |
| L6 | maximize Σ q · x (match quality) |
| L7 | minimize a deterministic hash-based tie-break |

After each level its optimal value is fixed as a constraint. Coverage therefore cannot be traded for quality, and the order of priorities is a design decision rather than a set of tuned weights. In L5, loads are integers, so the convex penalty is encoded exactly with ordered unit variables whose marginal costs never decrease. The penalty grows faster the further a listing is over its target. The L7 tie-break hashes the slot together with the pair, so identical inputs give identical results within a slot, while exact ties can rotate between slots instead of always favoring low ids.

### Candidate pruning without losing coverage

The full eligible graph can be large. For each seeker, the candidate set `C` contains:

1. the top-K apartments by match score;
2. up to M further apartments that are under-represented in other seekers' top-K;
3. every pair of a **maximum b-matching on the full graph** `P`, with seeker capacity 1 and listing capacity `cap_a`.

Step 3 guarantees that the optimum of L1 over `C` equals the optimum over `P`: pruning never reduces the number of seekers who can receive a first recommendation. The full-graph bound and the pruning counts are stored with every run.

### Solving

- PuLP with CBC, single-threaded, with a fixed seed and a deterministic build order. The model builder is independent of the solver.
- Each level is warm-started from the previous level's solution, which is always feasible.
- There are per-level and total time budgets, and node limits keep unproven results input-deterministic. A watchdog restarts a stalled solver process.
- Each level reports `OPTIMAL`, `FEASIBLE_NONOPTIMAL`, `SKIPPED` or `ERROR`, and the run reports `OPTIMAL`, `FEASIBLE_NONOPTIMAL` or `FALLBACK`. If the MILP fails, a deterministic greedy allocation over the same candidates and capacities is validated and used. If even that fails, the previous snapshot stays current.

### Snapshot semantics

Each run stores an immutable snapshot. When a seeker opens Top 3, each entry is shown only while the pair is still eligible and the seeker is still searching. Entries can disappear between runs but are never refilled mid-slot.

### Limitations and scope

- These are recommendations, not leases. Capacity limits exposure, not who gets a room, and applications are handled separately.
- The graph structure can leave some seekers with fewer than three items, or none.
- Not every run is proven optimal; the stored status says which runs are.
- Top 3 uses no exploration or reciprocity terms; it allocates on match scores alone.

## 4. Learning from user behavior

### Labels and data

| Event | Seeker label |
|---|---|
| Feed right swipe, Top 3 "Interested" | 1 |
| Feed left swipe, Top 3 "Not interested" | 0 |
| Displayed, no action | censored |
| Served but never displayed | excluded |

Each impression stores the serve-time feature snapshot, surface, position, model and configuration versions. Examples are recency-weighted, late actions are down-weighted, and repeated examples of one pair share a single pair weight. Owner decisions form a separate dataset and never change a seeker's label. Behavioral learning data is kept for a rolling window and deleted with the account.

### Hierarchical logistic regression

**Global layer (weekly).**

```
η = θ₀ + Σ_k a_k · r_k · (β_k · m_k + Σ_j c_kj · h_kj(x_k))      criterion weight + curve correction
       + interaction and social terms
       + missingness and position-bias terms                    (training only)
```

`h_kj` are hinge functions on the raw values, such as walking minutes or the price ratio, that let the model bend a curve without replacing it. The fit is a weighted log-loss with:
- Gaussian priors centered on the deterministic weights, so with no data the model *is* the deterministic ranking;
- a smoothness penalty on adjacent hinge coefficients;
- non-negativity constraints;
- hyperparameters chosen by grid search on a time-split validation set, using L-BFGS-B.

**Personal layer (nightly).** Per-user offsets on top of the fixed global model: a bias term, a scale on each criterion's contribution, and a few distance and price hinges. These are fitted by MAP with shrinkage set by empirical Bayes, so users with little data stay near the global model. Personal adjustments are clipped so that the distance and price curves remain monotone. When a user edits a preference, learning restarts for that criterion only.

**Evaluation.** AUC, log-loss and expected calibration error, with bootstrap confidence intervals, sign stability across runs, and a monotonicity check. A model whose learned curve rewards a worse match is rejected.

### Using a learned model

```
learned'   = quantile-map(learned)  onto the deterministic score distribution
display    = (1 − α) · deterministic + α · learned'
```

The blend weight α is a single marketplace-wide value set by the rollout stage:

| Stage | α | Entry gate (checked automatically, approved by a person) |
|---|---|---|
| 0 Deterministic | 0 | none |
| 1 Shadow | 0 | enough labelled displays from enough seekers over several weeks |
| 2 Low influence | 0.25 | shadow model beats deterministic on held-out data with a significant margin, is calibrated and monotone |
| 3 Stronger | 0.5 | after several weeks: no significant drop in positive-action rate, interleaving win rate significantly above 50%, no guardrail breach |
| 4 Mature | 0.8 | the same, with a larger label count |

From Stage 2, a small share of feed pages is explored or interleaved between models, and the propensities are logged. Top 3 never explores. A guardrail rolls back to the previous settings automatically if the positive-action rate falls significantly below the deterministic baseline or training fails repeatedly. The design also includes a reciprocity term for the feed, based on the estimated probability that the owner accepts. It stays at zero until an owner model is active.

### Status

Implemented and tested: datasets, both model layers, evaluation, the model registry, stage gates, rollback and the scheduled training jobs. The deployed system is at **Stage 0**: α = 0, and no learned model affects any score or ranking that users see. Moving beyond Stage 0 requires real usage data that a pre-launch application does not yet have. No accuracy or engagement results are claimed.
