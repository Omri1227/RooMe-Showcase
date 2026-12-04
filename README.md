# RooMe — Intelligent Apartment & Roommate Matching

**A full-stack mobile application for finding a shared apartment and the people who already live in it.** RooMe was built for the student rental market around Ben-Gurion University in Be'er Sheva. It combines compatibility scoring, graph search over a social network, a mixed-integer program over the whole marketplace, and a staged pipeline for learning from user behavior.

> This is a documentation-only showcase. The application source code, configuration, tuned parameters and data are private.

## The Problem

For many students in Be'er Sheva, renting means taking a room in an apartment that already has two or three roommates. Student life is concentrated in a few neighborhoods within walking distance of campus, so those roommates often become part of your daily social life. Rent, the walk to campus and the move-in date matter. So do the household questions: Does anyone smoke? How clean is the kitchen? Is the living room full of friends every Thursday? Do I already know someone who knows them?

The market runs on Facebook groups and WhatsApp chats. A listing is a post with a few photos and a price. Compatibility gets worked out one private message at a time. Popular posts collect dozens of replies, and a good apartment posted on a busy day sinks out of sight. The information is fragmented, matching is done by hand, and neither side can easily see who would actually fit.

## The Solution

RooMe matches seekers with an apartment *and* its household. Seekers describe their budget, lifestyle and what matters to them. Households describe the apartment, the current roommates and whom they are willing to take in. The app then:

- ranks eligible apartments in a swipe-style feed, each with an explainable match percentage;
- shows how the seeker is connected to the current roommates: a friend, a friend of a friend, a classmate, someone from the same hometown;
- gives each eligible seeker up to three recommendations twice a day ("Top 3"), allocated across the whole marketplace;
- handles applications and owner decisions, and reveals contact details only after a mutual match.

Each of these product questions maps onto a distinct computational problem:

| Product question | Computational problem | Approach |
|---|---|---|
| Does this apartment fit me, and do I fit it? | Multi-criteria scoring under hard constraints | Weighted, availability-normalized scoring |
| Do I know anyone who lives there? | Strongest bounded-length path in a weighted graph | Hop-layered dynamic programming (Bellman–Ford-style) |
| Which three apartments should each person see? | Allocation on a bipartite graph | Lexicographic mixed-integer linear programming |
| What does this person actually prefer? | Learning from implicit feedback | Hierarchical logistic regression with staged rollout |

## Engineering Highlights

<!-- Phase 2: algorithm slide 1 (local matching) -->
### 1. Local matching: weighted compatibility scoring

**Problem.** One seeker–apartment pair is judged on eleven criteria with different scales, including rent against budget, walking time to campus, age and study-year gaps with the current roommates, cleanliness and social habits, and smoking, pets and gender policies. People weigh these differently, and real profiles are often incomplete.

**Algorithm.** Deal-breakers are handled first as hard filters. For example, a smoker is never shown a household that does not accept smokers, and rent well beyond the seeker's budget is excluded. Every remaining pair receives an importance-weighted score:

```
score = 100 · Σ a_k · w_k · r_k · m_k  /  Σ a_k · w_k · r_k
```

Here `m_k ∈ [0,1]` is the match on criterion *k*, `w_k` is its base weight, `r_k` is the seeker's personal importance, and `a_k ∈ {0,1}` marks whether the criterion can be computed from real data.

**Why it fits.**
- **Importance changes the weight, not the curve.** Marking walking distance as important makes the walk count more, but it doesn't make a 15-minute walk score worse.
- **Missing data is neither a penalty nor free points.** An unavailable criterion leaves both the numerator and the denominator. A percentage based on fewer than two criteria is not shown.
- **The match is two-sided.** Smoking, pets and gender are checked from the seeker's preferences and from the household's admission policy. A seeker cannot discount the household's side by marking the criterion as unimportant.
- **The score is deterministic and explainable.** Every score can be reproduced from a stored feature snapshot and comes with a per-criterion breakdown.

**In the app.** The match percentage and breakdown on every feed card, and the applicant score that apartment owners see.

<!-- Phase 2: algorithm slide 2 (social graph) -->
### 2. Social graph: graph algorithms

**Problem.** In a tight student community, knowing someone in the apartment is one of the strongest signals there is. Some connections are direct, but many are indirect: a friend's roommate, a classmate of a friend.

**Model.** Users are vertices. Each pair of users has at most one undirected edge, which carries every relation between them: an accepted friendship, the same institution, degree and year, or the same hometown. Each combination of relations has a strength. A path's strength is the geometric mean of its edge strengths, multiplied by a decay factor that falls with each extra hop. Paths are limited to three edges.

**Algorithm.** A hop-layered dynamic program does three Bellman–Ford-style relaxation rounds. Layer *h* holds the strongest path of exactly *h* edges to each vertex, and the layers are compared at the end. Path value builds up monotonically along a path, so each layer extends the best paths of the previous one exactly. Keeping a second-best first hop lets the search exclude walks that revisit a vertex, so every result is a simple path.

**Why it fits.** Classic Bellman–Ford minimizes an additive cost. Here the goal is the *strongest* simple path, which without a length limit is a longest-path-type problem. The three-hop limit reflects how quickly an introduction loses meaning, and it keeps the search exact and cheap. The implementation is tested against brute-force path enumeration.

**In the app.** A "how you're connected" path on apartments and profiles, and a bounded social bonus added to the match score. The API returns only the relation types along a path, never internal weights.

<!-- Phase 2: algorithm slide 3 (global MILP) -->
### 3. Global matching: mixed-integer linear programming

**Problem.** If every seeker simply received their personal top three, the most attractive apartments would appear in nearly everyone's list. A household with one free room would be flooded with requests while other listings were never shown. Top 3 is a scarce, curated surface, so it is allocated *jointly* rather than ranked independently.

**Model.** Seekers and eligible apartments form a bipartite graph, with match scores as edge weights. A binary variable `x[u,a]` decides whether apartment *a* is recommended to seeker *u*, subject to:
- at most three recommendations per seeker, and at most one variable per pair;
- a per-listing recommendation capacity proportional to its share of the market's free rooms, with headroom.

**Objective.** A lexicographic sequence of seven solves. Each optimum is fixed as a constraint before the next level runs:
1. maximize the number of seekers who receive at least one, then two, then three recommendations;
2. maximize the number of listings that receive any exposure;
3. minimize allocation above each listing's proportional target, using a convex piecewise-linear penalty;
4. maximize total match quality;
5. apply a deterministic, hash-based tie-break.

**Why it fits.** The priorities are explicit and ordered: coverage, then exposure, then fairness, then quality. None of them is traded against another through hand-tuned weights. Constraints such as capacity and the three-item limit hold exactly, not approximately.

**Engineering.** Candidates are pruned per seeker. A maximum b-matching on the full graph is added back to the candidates, which guarantees that pruning cannot reduce first-recommendation coverage. The model is solved with PuLP/CBC under time budgets, with warm starts, an explicit quality status and a validated greedy fallback.

**In the app.** The Top 3 tab, recomputed at 00:00 and 12:00 Israel time. These are **recommendations, not leases**: capacity limits how often a listing is shown, not who gets the room. Not every seeker is guaranteed three items, and not every run is proven optimal. The run records which case occurred.

## Learning From User Behavior

The deterministic score encodes a sensible prior, but people's actual choices reveal more. RooMe includes a complete pipeline for moving gradually from fixed weights to personalized ranking.

- **Signals.** Right swipes and "Interested" are positive labels; left swipes and "Not interested" are negative. An item shown without any action is treated as censored, not negative. Each impression stores its serve-time features and its position, for bias correction.
- **Hierarchical logistic regression.** A *global* layer, retrained weekly, learns per-criterion coefficients and small curve corrections. Gaussian priors centered on the deterministic weights regularize it, so with no data it reduces to the deterministic ranking. A *personal* layer, refit nightly, adds per-user adjustments that are shrunk toward the global model. A model whose learned curves are not monotone in match quality is rejected.
- **Controlled rollout.** Learned scores are blended as `(1 − α) · deterministic + α · learned`. The blend weight α increases through gated stages, each requiring enough data and a statistically significant improvement over the deterministic model. An automatic guardrail rolls back if engagement drops.

**Current status.** The datasets, training, evaluation, model registry, rollout controls and scheduled jobs are implemented and tested. The deployed system runs at **Stage 0 (α = 0)**: every ranking and percentage users see is deterministic. No learned model currently influences recommendations, and none will until real usage data passes the gates.

## Architecture & Deployment

<!-- Phase 2: architecture diagram and app screenshots -->
- **Client:** Flutter/Dart with Riverpod. The UI sits on a pure-Dart application core that handles sessions, repositories, typed errors, pagination and a read-only offline cache.
- **API contract:** FastAPI serves a versioned REST API (`/api/v1`). Its OpenAPI specification generates the Dart transport client, so the client and server cannot drift apart silently.
- **Domain services:** eligibility, scoring, the social graph, Top 3 optimization, learning, applications and the apartment lifecycle are separate services behind the API.
- **Persistence:** SQLModel on SQLite, with Alembic migrations that are tested in both directions. A unit-of-work boundary keeps multi-step writes atomic.
- **Background worker:** a separate APScheduler process runs Top 3, model training, retries and cleanup. A database lease ensures that only one scheduler is active, and per-slot job tracking makes runs idempotent. The optimizer runs outside a long database transaction and publishes its snapshot atomically.
- **Images:** a private Cloudflare R2 bucket. Clients upload through presigned URLs, and images are served through short-lived signed URLs. Location metadata is stripped, and GPS-tagged uploads are refused.
- **Google Maps:** used server-side only. Geocoding validates an owner's address at building level, and the Routes API computes walking time to the nearest campus gate, which feeds the walking-distance criterion. Exact addresses stay hidden until a match.
- **Deployment:** a Docker image on Railway. The API and the worker run as separate processes in one container that shares a SQLite volume, with health checks and a single replica.

**Status.** The backend is deployed on Railway as a pre-release environment, populated with a seeded demo community for testing. The iOS client is in pre-release device testing. The app has not launched publicly, so there are no usage or performance figures to report.

## Technical Documentation

- [Algorithms](docs/algorithms.md): the scoring model, the graph search, the MILP formulation and the learning pipeline in more depth, including their limitations.
- [Architecture](docs/architecture.md): the client, API, persistence, worker, storage and deployment, and the reasoning behind them.
