# Core algorithms

## 1. Personalized local ranking

For each eligible seeker–listing pair, the system evaluates compatibility across attributes such as budget, location and household preferences. An importance-weighted score is normalized over available components, so missing inputs are excluded rather than treated as zero compatibility. Selected criteria evaluate compatibility from both sides. A bounded social connection bonus contributes to the displayed match score. A separate ranking layer supports learned contributions and staged rollout; the deterministic score remains a reproducible baseline.

Conceptually, for available features A, base weights w, user importance multipliers r and normalized compatibility m:

`base = 100 × sum(A × w × r × m) / sum(A × w × r)`

This is a conceptual description, not a release of the project's configured feature curves or parameters. Eligibility is checked separately from compatibility.

## 2. Social graph search

The graph is undirected, with users as vertices and a single edge per pair that can represent multiple kinds of social relationships. The search finds a strongest simple path of at most three edges from one seeker to relevant roommates. It is a Bellman–Ford-inspired, hop-layered dynamic program, rather than ordinary shortest-path Bellman–Ford.

- Expand one hop at a time; retain the best comparable path values within a layer.
- At the second layer, retain enough alternatives to exclude a repeated target at the third layer.
- Compare candidates across layers using connection strength, then shorter paths and lower cumulative weight. Exact scoring ties are handled deterministically; a displayed representative can be sampled among equivalent paths.
- Return no connection bonus when no eligible short path exists.

For a fixed hop count, multiplying positive edge bonuses preserves ordering; the implementation uses exact arithmetic to compare equivalent candidates. Graph versioning supports reuse of computed graph context.

## 3. Global allocation (Top3)

Every 12 hours, an independent worker constructs eligible seeker–listing pairs and uses a mixed-integer linear program (PuLP/CBC) to recommend up to three listings per eligible seeker. The system uses binary decision variables, unique pairs, seeker limits and listing-specific recommendation capacities. These capacities limit recommendations, not confirmed room reservations.

The objective is lexicographic: maximize coverage of first, second and third recommendations in order; maximize listing coverage; reduce over-allocation; maximize match quality; then apply a deterministic slot-dependent tie-break. Each solved objective is carried forward as a constraint. Coverage-preserving candidate augmentation uses a maximum b-matching on the full eligible graph so pruning does not reduce achievable first-recommendation coverage.

The solver has bounded execution time, warm starts and explicit solution-quality statuses. A feasible incumbent or validated greedy fallback can be used when full optimality is not proven. Results are stored as a snapshot; eligibility is rechecked when they are read. The system does not claim that all users receive three recommendations or that every run is globally optimal.
