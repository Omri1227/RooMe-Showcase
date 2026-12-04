# Technical Documentation

[← Back to README](../README.md)

RooMe combines four algorithmic components and one system architecture. Each has its own deep dive:

| Document | Question it answers | Core technique | Runs | Status |
|---|---|---|---|---|
| [Local matching](local-matching.md) | How well do one seeker and one apartment fit each other? | Hard filters + importance-weighted, availability-normalized scoring | On request | Live |
| [Social graph](social-graph.md) | How is this seeker connected to the current roommates? | Weighted graph; hop-layered dynamic programming (≤ 3 edges) | On request, cached per graph version | Live |
| [Global matching](global-matching.md) | Which apartments should each seeker be recommended, given everyone else? | Bipartite graph; seven-level lexicographic MILP; maximum b-matching | Twice a day, background worker | Live |
| [Personalized learning](personalized-learning.md) | Should observed behavior adjust the scores, and for whom? | Hierarchical logistic regression; gated rollout | Nightly and weekly, background worker | Implemented; Stage 0, so no influence on rankings |
| [Architecture](architecture.md) | How is the system built, deployed and kept reliable? | Flutter/Riverpod, FastAPI, SQLite/Alembic, worker, R2, Google Maps, Railway | — | Pre-release deployment |

## How the pieces fit together

```
hard filters ──► local score ──┐
                               ├──► match score ──► feed ranking
social graph ──► social bonus ─┘          │
                                          └──► Top 3 MILP (edge weights) ──► Top 3 snapshot

likes / passes ──► impressions + feature snapshots ──► learning pipeline
                                                         (α = 0 today: no effect on the match score)
```

- The **match score** is produced by local matching and the social bonus.
- The **MILP consumes match scores**. It does not compute compatibility.
- The **learning layer** is built to blend into the match score through α, which is currently 0.

Configured weights, curves, thresholds and time budgets are versioned and not published. Numbers in the deep dives are either structural (such as the three-hop bound, three recommendations per seeker and seven optimization levels) or explicitly labeled as illustrative.
