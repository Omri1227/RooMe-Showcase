# RooMe | Intelligent roommate matching

**A full-stack application combining personalized apartment ranking, social graph search and market-wide mathematical optimization.**

RooMe helps people discover shared apartments that fit their preferences and find relevant social connections with existing roommates. It combines an interactive discovery feed with a twice-daily set of up to three recommendations per eligible seeker.

## Engineering highlights

| Component | Approach |
|---|---|
| Local ranking | Weighted, availability-normalized compatibility scoring; personal preference importance, two-sided compatibility and social proximity. |
| Global recommendations | Lexicographic mixed-integer linear programming (MILP) with seven optimization stages, candidate pruning and a validated fallback. |
| Social graph | Hop-layered dynamic programming inspired by Bellman–Ford; strongest simple connection within three edges. |
| Full-stack architecture | Python/FastAPI, SQLModel, SQLite, Alembic, Flutter/Dart, Riverpod, OpenAPI-generated client and a separate scheduled-job worker. |

## How the system works

```mermaid
flowchart LR
    U[Seeker] --> C[Flutter client]
    C --> A[FastAPI / REST API]
    A --> E[Eligibility + ranking]
    G[Social graph] --> E
    E --> C
    A --> D[(Database)]
    W[Scheduled worker] --> O[Global MILP]
    D --> O
    O --> D
    D --> A
```

The local ranking engine evaluates compatible candidate listings for an individual seeker. The global optimizer instead considers all eligible seeker–listing pairs, balancing recommendation coverage, listing exposure, allocation fairness and match quality. Recommendations are not confirmed leases or bookings.

## Technical documentation

- [Core algorithms](docs/algorithms.md) — ranking, graph search and global optimization.
- [System architecture](docs/architecture.md) — client, API, persistence and worker responsibilities.

## Project scope

This repository is a documentation-only portfolio showcase. The application source code, production configuration, proprietary parameters and user data are not included. The diagrams are simplified engineering illustrations, not screenshots or measured results.
