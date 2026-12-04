# RooMe — Intelligent Apartment & Roommate Matching

**A full-stack mobile application for finding a shared apartment and the people who already live in it.** It was built for the student rental market around Ben-Gurion University in Be'er Sheva, and it combines compatibility scoring, graph search, mixed-integer optimization and a staged machine-learning pipeline.

> This is a documentation-only showcase. The application source code, configuration, tuned parameters and data are private.

## The Problem

For many students in Be'er Sheva, renting means taking a room in an apartment that already has two or three roommates. Student life is concentrated in a few neighborhoods within walking distance of campus, so those roommates often become part of your daily social life. Rent, the walk to campus and the move-in date matter. So do the household questions: Does anyone smoke? How clean is the kitchen? Is the living room full of friends every Thursday? Do I already know someone who knows them?

The market runs on Facebook groups and WhatsApp chats. A listing is a post with a few photos and a price. Compatibility gets worked out one private message at a time. Popular posts collect dozens of replies, and a good apartment posted on a busy day sinks out of sight. The information is fragmented, matching is done by hand, and neither side can easily see who would actually fit.

## The Solution

RooMe matches seekers with an apartment *and* its household. Seekers swipe through a feed of eligible apartments, each with an explainable match percentage and their connection to the current roommates. Twice a day, they receive up to three curated recommendations. Owners review scored applicants, and contact details are revealed only after a mutual match.

<!-- Phase 2: two-phone seeker/owner workflow GIF -->

Each product question maps onto a distinct computational problem:

| Product question | Computational problem | Approach |
|---|---|---|
| Does this apartment fit me, and do I fit it? | Multi-criteria scoring under hard constraints | Weighted, availability-normalized scoring |
| Do I know anyone who lives there? | Strongest bounded-length path in a weighted graph | Hop-layered dynamic programming (Bellman–Ford-style) |
| Which three apartments should each person see? | Allocation on a bipartite graph | Lexicographic mixed-integer linear programming |
| What does this person actually prefer? | Learning from implicit feedback | Hierarchical logistic regression with staged rollout |

## Engineering Highlights

<!-- Phase 2: Local Matching slide -->
### 1. Local matching: weighted compatibility scoring

Fit depends on eleven criteria, from rent and walking time to roommates' ages, cleanliness, smoking and pets. People weigh these differently, and profiles are often incomplete. Deal-breakers are **hard filters**, applied in both directions: the household's rules and the seeker's. The remaining pairs get an **importance-weighted average** of per-criterion matches. Importance changes a criterion's weight, never its curve. Missing data is removed from the calculation, not counted as a mismatch. Users see a percentage with a per-criterion breakdown.

→ [Deep dive: formula, worked example, two-sided compatibility](docs/local-matching.md)

<!-- Phase 2: Social Graph slide -->
### 2. Social graph: hop-layered dynamic programming

Knowing someone in the apartment matters. Users form a **weighted graph** whose edges are friendships, shared degree and year, and shared hometown. A friend's friend can be a stronger connection than a direct hometown link, so neither fewest-hops nor classic shortest-path search fits. A **three-round, Bellman–Ford-style dynamic program** finds the exact strongest *simple* path of up to three edges, verified against brute force. Users see "how you're connected" to the current roommates, and the match score gets a bounded bonus.

→ [Deep dive: path strength, algorithm, simple-path handling, complexity](docs/social-graph.md)

<!-- Phase 2: Global MILP slide -->
### 3. Global matching: lexicographic MILP

If everyone received their personal top three, the same few apartments would be recommended to everyone. Top 3 is therefore solved as an **allocation on a bipartite graph** of seekers and apartments, with match scores as edge weights. A **mixed-integer linear program** optimizes seven levels in strict priority order: seekers with at least one, two and three recommendations; listings with exposure; fairness relative to free rooms; match quality; then a deterministic tie-break. A **maximum b-matching** guarantees that candidate pruning never reduces first-recommendation coverage. These are recommendations, not leases.

→ [Deep dive: formulation, the seven levels, pruning proof, solver and fallback](docs/global-matching.md)

<!-- Phase 2: Personalized Learning visualization -->
### 4. Personalized learning: hierarchical logistic regression

Fixed weights are a reasoned starting point; behavior reveals more. Swipes become **implicit-feedback labels** on immutable feature snapshots. A global logistic model learns per-criterion weights and curve corrections, regularized toward the deterministic weights. Per-user adjustments are then shrunk toward the global model, so new users start from it. Learned scores are blended in through α, which increases only after gates on data volume and significant improvement are passed. **Current status:** the pipeline is implemented and tested, but the deployment runs at Stage 0 (α = 0). No learned model affects what users see.

→ [Deep dive: model, priors, worked example, evaluation and rollout](docs/personalized-learning.md)

## Architecture & Deployment

<!-- Phase 2: architecture diagram -->
- **Flutter/Dart + Riverpod** client with a Dart API client **generated from the OpenAPI contract** of a versioned **FastAPI** REST API.
- **Domain services** share one set of eligibility rules, so the feed, Top 3 and the optimizer cannot disagree.
- **SQLModel + SQLite + Alembic**, with transactional writes and reversible, tested migrations.
- **A separate worker process** runs the scheduled optimization and training. A database lease and per-slot job records prevent duplicate runs.
- **Cloudflare R2** stores images privately and serves them through short-lived signed URLs. **Google Maps** runs server-side only, to validate addresses and compute walking times to campus.
- **Railway** hosts a pre-release deployment: the API and the worker run as two processes in one container, sharing the SQLite volume. There is no public launch yet.

→ [Deep dive: architecture decisions, reliability and trade-offs](docs/architecture.md)

## Technical Documentation

| Document | Covers |
|---|---|
| [Local matching](docs/local-matching.md) | Hard filters, the scoring formula, missing data, explainability |
| [Social graph](docs/social-graph.md) | Graph model, hop-layered DP, correctness, complexity |
| [Global matching](docs/global-matching.md) | Bipartite MILP, seven lexicographic levels, pruning, solver |
| [Personalized learning](docs/personalized-learning.md) | Hierarchical logistic regression, rollout, current status |
| [Architecture](docs/architecture.md) | Client, API, persistence, worker, R2, Maps, Railway |

An [overview of how the components connect](docs/algorithms.md) is also available.
