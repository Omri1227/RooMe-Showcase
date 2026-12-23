# Technical Documentation

[← Back to README](../README.md)

RooMe combines four algorithmic components and one system architecture. Each has its own deep dive. Prefer pictures? Start with a demo or a case study.

| Topic | Interactive | Illustrated case study | Code |
|---|---|---|---|
| Match scoring and learning | [Open the demo](https://omri1227.github.io/RooMe-Showcase/interactive/match-scoring/) | [PDF, 15 pages](case-studies/match-scoring.pdf) | [Scoring](../engineering-examples/compatibility_scoring/scoring.py), [learning](../engineering-examples/personalized_learning/hierarchy.py) |
| Social graph | [Open the demo](https://omri1227.github.io/RooMe-Showcase/interactive/social-graph/) | [PDF, 13 pages](case-studies/social-graph.pdf) | [Implementation](../engineering-examples/social_graph/strongest_path.py) |
| Global optimization | [Open the demo](https://omri1227.github.io/RooMe-Showcase/interactive/global-optimization/) | [PDF, 14 pages](case-studies/global-optimization.pdf) | [Implementation](../engineering-examples/global_optimization/optimizer.py) |
| System architecture | [Open the demo](https://omri1227.github.io/RooMe-Showcase/interactive/architecture/) | [PDF, 6 pages](case-studies/architecture.pdf) | [Data models](../engineering-examples/data_models/models.py) |

## Deep dives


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
