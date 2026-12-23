# Social Graph: Hop-Layered Dynamic Programming

[← Back to README](../README.md) · [Documentation index](README.md)

**[▶ Try the interactive demo](https://omri1227.github.io/RooMe-Showcase/interactive/social-graph/)** · [View implementation](../engineering-examples/social_graph/strongest_path.py) · [Illustrated case study (PDF, 13 pages)](case-studies/social-graph.pdf)

<img src="../media/diagrams/social-graph.webp" alt="A graph of 19 fictional students. The strongest path from Noa to Omer runs through Daniel." width="760">

In Be'er Sheva's student community, "I already know someone who lives there" is often the deciding factor. The social graph answers: **what is the strongest short chain of relationships between this seeker and the current roommates of an apartment?** The result is shown as a connection path and adds a bounded bonus to the [match score](local-matching.md).

> Edge strengths and decay factors are versioned configuration and are not published. Numbers marked **illustrative** are for explanation only.

## 1. Graph representation

| Element | Definition |
|---|---|
| Vertices | onboarded, non-deleted users (inactive accounts included, so a roommate who is not actively searching still counts) |
| `FRIEND` relation | an accepted in-app friendship |
| `FULL_ACADEMIC` relation | same institution, same degree program and same academic year; an "Other" degree never matches |
| `SAME_ORIGIN` relation | the same Israeli hometown, or abroad and the same country |
| Edge | undirected, **at most one per pair**, labeled with the *set* of relations (a bit mask) |
| Edge strength `b(e)` | a direct bonus for each of the seven possible relation sets |
| Edge weight | a secondary cost for each relation set, used only for tie-breaking |

Merging relations onto one edge is deliberate. A classmate who is also a friend is a single, stronger connection, not two parallel paths. A combined relation counts as one hop.

Academic and hometown relations are *group* relations: everyone in a group is connected to everyone else, so each group forms a clique. The graph is stored as an adjacency map `{user: {neighbor: relation mask}}`, built from the database in one pass, and it is immutable once built.

## 2. Path strength

For a path `e₁ … e_h` with `h ≤ 3`:

```
strength(path) = (b(e₁) · b(e₂) · … · b(e_h))^(1/h) · f(h)
```

This is the geometric mean of the edge strengths times a decay factor `f(1) > f(2) > f(3)`. Paths are ranked by:

1. higher strength;
2. fewer hops;
3. lower total edge weight;
4. among paths that are still exactly tied, one is chosen uniformly at random **for display only**.

Steps 1–3 are deterministic and fully determine the bonus. Step 4 affects only which equivalent path is drawn on screen.

**Why the geometric mean.** It measures the *typical* strength of a chain without letting a longer chain win just by accumulating more terms. The decay factor then states explicitly how much an extra hop costs.

## 3. Why ordinary shortest-path search doesn't fit

Illustrative strengths: friend 8, classmate 5, same hometown 2; decay 1.0 / 0.7 / 0.5.

| Path from seeker to a roommate | Hops | Strength |
|---|---|---|
| Same hometown (direct) | 1 | 2 × 1.0 = **2.0** |
| Friend → friend | 2 | 8 × 0.7 = **5.6** |
| Friend → friend → friend | 3 | 8 × 0.5 = **4.0** |

- **Fewest hops (BFS)** picks the hometown edge, but a friend's friend is the stronger connection.
- **Classic Bellman–Ford or Dijkstra** minimize an *additive* cost over paths of any length. Here the objective is a length-normalized product, it is *maximized*, and its value depends on the hop count through both `1/h` and `f(h)`. There is no single additive edge cost whose shortest path is the strongest path.
- **Unbounded strongest simple path** is a longest-path-type problem, which is NP-hard in general.

The search is therefore bounded at three hops. That matches the product reality, since a friend of a friend of a friend is about as far as an introduction still means something. It also makes an exact algorithm cheap.

## 4. The algorithm

For a fixed hop count `h`, `x ↦ x^(1/h) · f(h)` is strictly increasing. Within a layer it is therefore enough to compare the **product** of edge strengths, with a lower total weight as the tie-breaker. A value within a layer is the pair `(product, −weight)`, compared lexicographically. Appending an edge multiplies the first component by a positive integer and subtracts a weight from the second, so the order is preserved. As a result, the best `h`-edge path to `v` extends a best `(h−1)`-edge path to one of `v`'s neighbors. This is exactly the substructure that Bellman–Ford relaxation relies on, applied for three rounds with layers kept separate.

```
# layer 1: direct neighbors of the source s
for (a, rel) in N(s):
    L1[a] = (b(rel), -w(rel))

# layer 2: one relaxation round; keep the best AND second-best first hop per node
for a in L1:
    for (v, rel) in N(a):
        if v == s: continue                       # never revisit the source
        L2[v].add(value = extend(L1[a], rel), first_hop = a)

# layer 3: computed lazily, only for the targets actually asked about
def layer3(t):
    best = None
    for (v, rel) in N(t):
        if v == s or v not in L2: continue
        prefix = L2[v].best_excluding(first_hop = t)   # s→t→v→t would revisit t
        if prefix: best = max(best, extend(prefix, rel))
    return best

best_path(s, targets) = max over t in targets, h in {1,2,3} of rank(L_h[t])
```

### Keeping paths simple

With at most three edges, a walk can repeat a vertex in only two ways:

- it returns to the source, which is excluded at layers 2 and 3;
- it has the form `s → t → v → t`, revisiting its own target.

To exclude the second case without losing the optimum, layer 2 stores, for each vertex, both the best and the second-best value together with the first hops that achieve them. If the best two-edge prefix to `v` starts at `t`, layer 3 falls back to the best prefix that doesn't. No other repeats are possible at this length, so the result is the exact strongest **simple** path of up to three edges under the defined ranking. This guarantee holds for that bound and that ranking only. It is not a general strongest-path algorithm.

### Exact comparison across layers

Strengths with different `h` involve different roots. Comparing them in floating point could turn real ties into arbitrary orderings. The implementation keeps edge strengths as integers and weights in tenths, and it compares strengths across layers through the exact rational quantity `product^(6/h) · f(h)^6`, using rational arithmetic. Ties are therefore real ties, and step 2 (fewer hops) decides them.

### Deterministic results, uniform display

Each layer keeps *every* predecessor that reaches the optimum, together with counts. The bonus, the hop count and the weight are deterministic. When several paths are exactly tied, including ties across different roommates of the same apartment, the displayed path is sampled uniformly among all of them, weighted by how many optimal paths each target has.

## 5. Complexity

Let `deg(v)` be the degree of `v` and `N(s)` the neighbors of the source.

| Step | Time | Space |
|---|---|---|
| Build the graph | O(V + E), where group cliques contribute Σ C(g, 2) edges | O(V + E) |
| Layers 1–2 for one source | O(deg(s) + Σ_{a ∈ N(s)} deg(a)) | O(vertices within two hops), plus tie lists |
| Layer 3 for one target | O(deg(t)) | O(1) beyond the tie list |
| Best path to an apartment's roommates | O(Σ_{t ∈ roommates} deg(t)) after layers 1–2 | — |

An earlier version copied tie lists when excluding a first hop, which made dense cliques cubic. The current version shares the lists and records only the hop to skip.

**The main cost driver is a large hometown group.** A clique of size `g` gives each member degree about `g`, so layer 2 approaches O(g²) for a source inside it. This is acceptable at the current scale and is the first thing to measure as the user base grows. Possible mitigations include treating group membership as a hub vertex rather than a clique.

## 6. Caching and consistency

- The graph is built in memory and cached under a version counter stored in the database.
- Every write that changes the graph increments the counter **in the same transaction**: accepting a friendship, unfriending, completing a profile, changing institution, degree, year or hometown, or deleting an account.
- A request compares the version visible in its own read session with the cached version, and rebuilds from that same session if they differ. The graph a request uses is therefore always consistent with the rest of the data it reads.
- Single-source layer results are memoized per graph version in a bounded LRU cache.

## 7. Verification

- A brute-force enumeration of all simple paths of up to three edges is compared with the dynamic program on seeded random graphs. Targeted tests cover exact ties, walks back through the source or the target, and the fallback to the second-best first hop.
- During development, the target-exclusion logic was removed by hand to confirm that those tests fail without it.
- Property tests check that the bonus stays within its bounds for every path shape, that a stronger edge never lowers it, and that an extra hop of equal strength always lowers it.
- Concurrency tests cover graph-version bumps under simultaneous writes.

## 8. What the user sees

<img src="../media/screenshots/02-roommates-and-connections.webp" alt="Apartment page showing the connection You, Daniel Katz, Omer Cohen" width="300">

- **On an apartment:** "how you're connected" to the current roommates, for example *you → Dana (friend) → Yossi (same degree and year)*.
- **On a profile:** the same path to another user, and friend suggestions that put people within reach first.
- **In the score:** a bounded social bonus added to the deterministic score, then capped at 100.
- **Privacy:** the API returns the people on the path and the relation types of each edge, never edge weights, strengths or numeric values. If no path of three hops or fewer exists, the response contains no path and the bonus is zero.

## 9. Limitations

- Relations are binary facts from profiles and friendships. Tie strength is fixed per relation type, not learned from interaction.
- The three-hop bound is a modeling decision. Beyond three hops, the system reports "no connection".
- Dense hometown cliques are the main scaling risk (§5).
