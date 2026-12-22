# Architecture

[← Back to README](../README.md) · [Documentation index](README.md)

**[▶ Try the interactive demo](https://omri1227.github.io/RooMe-Showcase/interactive/architecture/)** · [Illustrated case study (PDF, 6 pages)](case-studies/architecture.pdf)

<img src="../media/diagrams/architecture.webp" alt="The app talks to an API. The API and a worker share one database in one container." width="760">

This document describes how the system is structured and, above all, why. The algorithms that run inside it are covered in [local matching](local-matching.md), [social graph](social-graph.md), [global matching](global-matching.md) and [personalized learning](personalized-learning.md).

```mermaid
flowchart LR
    subgraph Client["iOS client (Flutter)"]
      UI[Flutter UI + Riverpod] --> Core[Pure-Dart core]
      Core --> Gen[Generated OpenAPI client]
    end
    Gen -->|REST /api/v1| API[FastAPI]
    API --> Svc[Domain services]
    Svc --> Score[Scoring + hard filters]
    Svc --> Graph[Social graph cache]
    Svc --> DB[(SQLite via SQLModel)]
    Worker[Scheduled worker] --> MILP[Top 3 MILP]
    Worker --> Learn[Model training]
    MILP --> DB
    Learn --> DB
    Svc --> Maps[Google Geocoding + Routes]
    Svc -.->|presign| R2[(Cloudflare R2, private)]
    Client -.->|signed upload / download| R2
```

## Key decisions at a glance

| Decision | Why | Cost accepted |
|---|---|---|
| A contract-first REST API with a generated Dart client | Client and server can't drift silently; one source of truth for types and error codes | Contract changes need a deliberate regeneration step |
| A pure-Dart core under the Flutter UI | Business logic (sessions, paging, caching, errors) is testable without widgets | An extra layer to maintain |
| Shared eligibility rules for every surface | The feed, Top 3, the optimizer and the actions cannot disagree about who may see what | Rules live in one place and must stay pure functions |
| A separate worker process for scheduled jobs | Long optimization and training never block API requests | Coordination through the database (lease, job records) |
| SQLite with WAL and one replica | Simple, transactional and inspectable at pre-launch scale; no separate database to operate | Single-writer database and single host; see [Trade-offs](#trade-offs-and-what-would-change-at-scale) |
| Versioned configuration recorded on every result | Any score, snapshot or model can be traced to the exact rules that produced it | More metadata on every row |
| Private object storage with signed URLs | Images are never publicly addressable; the API never proxies image bytes | URL expiry has to be handled by the client cache |
| Server-side Maps only | The API key never ships in the app; distances are computed once and reused | Distances can be pending when the provider is unavailable |

## Client

- **Flutter/Dart with Riverpod.** Presentation and state management sit on a pure-Dart application core. The core owns sessions and token refresh, repositories, typed errors, cursor pagination and a read-only offline cache. It has no Flutter dependency, so it is tested without the UI.
- **Generated transport layer.** The Dart API client is generated from the server's OpenAPI specification. A contract change shows up as a compile-time difference, not a runtime surprise.
- **Offline behavior.** Previously loaded data can be read offline. Writes require a connection. That avoids conflict resolution for actions that other people depend on, such as applications and owner decisions.
- **Localization.** The API uses stable English codes for every enumeration. The client maps them to Hebrew, in a right-to-left UI, or to English.
- **Image caching.** The disk cache is keyed by the object URL without its signature, so a renewed signed URL doesn't re-download an image.

## API

- **Versioned REST** under `/api/v1`. Within a version, only backward-compatible changes are allowed: new optional fields, endpoints, enum values and error codes. Clients must tolerate unknown values.
- **One error envelope** (`{"error": {"code", "message", "details"}}`) with stable codes, listed per endpoint in the specification. Clients branch on the code, never on the message text.
- **Cursor pagination** for growing lists such as applicants and matches. The feed is served in ranked batches.
- **Authentication:** short-lived access tokens with refresh tokens that rotate on every use. Reusing a refresh token is refused.
- **FastAPI** was chosen because the OpenAPI document is derived from typed request and response models, which is what makes the generated client reliable. The scientific Python stack (SciPy, PuLP) is also available in-process for the optimizer and the learning pipeline.

## Domain services

Each business area is a separate service behind the API: eligibility and hard filters, scoring, the social graph, ranking and Top 3, learning, applications, invitations and roommates, the apartment lifecycle, addresses and distances, notifications, and storage. Routers stay thin. Services own the rules and the transactions.

The eligibility and hard-filter rules are pure functions shared by the feed, Top 3 candidate generation, the optimizer and the like and interest actions. The scoring engine re-checks the price cutoff and the household's admission policies itself, so no caller can score a pair that breaks them.

## Persistence

- **SQLModel on SQLite** in WAL mode, with **Alembic** migrations. Each migration is tested upgrade → downgrade → re-upgrade, and a drift check confirms that the models match the schema.
- **Unit of work.** A multi-step write commits or rolls back as one transaction, and read sessions are read-only. Concurrency tests cover competing writes to shared resources: rooms, roommate moves, friendships, ownership transfers, the social graph version and the Top 3 run.
- **Cache consistency.** The in-memory social graph is keyed by a version counter that graph-changing writes increment inside their own transaction. A request rebuilds the graph only if the version visible in its own session has changed ([details](social-graph.md#6-caching-and-consistency)).
- **Versioned configuration.** Scoring, feature, dataset, model, rollout and optimizer configurations each carry a version, and the versions in force are stored with every impression, training run and optimization run.

## Background worker

A separate process, built on APScheduler, runs the scheduled jobs: the [Top 3 optimization](global-matching.md) twice a day, nightly and weekly [model training](personalized-learning.md), retries for addresses and walking distances that failed because of the provider, expiry jobs, storage cleanup and maintenance.

- **Single active scheduler.** A lease stored in the database decides which worker owns the scheduler, so a restart or a second instance cannot double-run jobs.
- **Idempotent slots.** Each job run is recorded per time slot, and a slot that has already succeeded is not executed again.
- **Robust triggers.** Jobs fire from a slot schedule computed explicitly in local time, not from a plain cron trigger, so daylight-saving changes and clock jumps cannot skip or repeat a slot.
- **Long work outside transactions.** The Top 3 market is read in one consistent read transaction. The MILP is then solved with no transaction open, and the validated result is published atomically.
- **Observable status.** Each run stores its lifecycle status and, for Top 3, its optimization quality and per-level solver statistics. An internal health check reports worker liveness and job health.

## External services

### Cloudflare R2: private image storage

- The bucket is **private**. The server issues presigned upload URLs, and clients upload directly to R2, so uploads and downloads never pass through the API. The server only reads the start of each file to verify it.
- The database stores object references. Responses carry **short-lived signed download URLs**. An unsigned URL is refused.
- **Location privacy:** the client strips image metadata before upload, and the server rejects GPS-tagged images.
- Uploads that are never attached to a profile or apartment are released and deleted by the worker.

### Google Maps: server-side addresses and distances

- Calls are made **only from the server**, so the API key never reaches the app.
- The **Geocoding API** validates an owner's address at building level. A less precise result needs the owner's confirmation and is marked as approximate, or it is refused.
- The **Routes API** computes walking time and distance from the apartment to each campus's gates and stores the nearest one. This is the input to the walking-distance criterion.
- Provider failures leave the address or distance pending, and the worker retries it. Daily usage guards cap cost. Distances are never invented: a missing distance is treated as unavailable in scoring.
- Seekers see rounded minutes and meters. Exact coordinates and building numbers are not shown before a match.

### Built, but not active in the beta

Push delivery, Facebook friend sync, email delivery, crash reporting and analytics are implemented behind provider interfaces and switched off.

## Deployment

- **Railway**, built from a Dockerfile, with a persistent volume for the database and a readiness health check (database reachable, migrations at head) on each deploy.
- **API and worker in one container, as two processes.** A Railway volume attaches to a single service, and both processes need the same SQLite file. The entrypoint runs migrations, starts both processes, and exits if either one stops, so the platform restarts the whole container. Exactly one replica runs.
- **Deploys** are built from a dedicated deployment branch. Before a schema upgrade, the database is backed up and the upgrade is rehearsed on a copy of that backup.

**Status.** The backend is deployed on Railway as a pre-release environment with a seeded demo community. The deployment was verified end to end in October 2026, including private image delivery through R2, Maps-backed address validation and walking-distance computation, and the scheduled worker. The iOS client is in pre-release device testing. There is no public launch, and no production traffic or performance figures are claimed.

## Reliability and privacy

- **Failure states are explicit.** Optimizer runs report `OPTIMAL`, `FEASIBLE_NONOPTIMAL` or `FALLBACK`. Address and distance computations report pending or failed states, and the client has dedicated offline and storage-unavailable states.
- **Data minimization.** Contact details are revealed only after a mutual match. Social paths expose relation types, never weights. Social edge strengths and learned-model parameters are never sent to the client.
- **Retention.** Behavioral learning data is kept for a rolling window. Account deletion removes sign-in details, contact details, friendships and learning data. An anonymous record stays, so other people's history remains consistent.
- **Rate limiting** on sign-in. Errors are returned in one format, without stack traces or framework banners.

## Testing approach

- Domain unit tests, including exact reproduction of reference scoring examples.
- **Brute-force cross-checks** for the graph search and for the optimizer on small markets. During development, key steps were removed by hand to confirm that the tests fail without them.
- **Contract tests:** the committed OpenAPI snapshot must equal the document the code generates, every operation follows the versioning and error-envelope rules, and every error code observed in the test suite must be documented.
- Integration tests, and **concurrency tests** for contested writes.
- **Migration tests** (upgrade, downgrade and re-upgrade) and drift checks.
- Failure-path tests for the optimizer (timeouts, solver stalls, fallback) and for external providers (Maps outages, storage unavailable).

## Trade-offs and what would change at scale

- **SQLite → a client-server database.** SQLite keeps a single-host deployment simple and fully transactional. Moving the worker to its own host, or running several API replicas, would require PostgreSQL or similar. The API and the worker already communicate only through the database, so the process design would not change.
- **The in-process graph cache** is per API process. With several replicas, each would hold its own copy. That stays correct, because version checks happen per request, but it is duplicated work.
- **Dense hometown cliques** are the first graph-scaling risk ([details](social-graph.md#5-complexity)).
- **MILP solve time** grows with market size. It is bounded by candidate pruning and time budgets, and an honest status is reported when optimality isn't proven ([details](global-matching.md#6-solving)).
