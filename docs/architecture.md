# Architecture

This document describes how the system is structured and why. The algorithms themselves are covered in [algorithms.md](algorithms.md).

<!-- Phase 2: architecture visual (replaces or accompanies the diagram below) -->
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

## Client

- **Flutter/Dart with Riverpod.** Presentation and state management sit on top of a pure-Dart application core. The core owns sessions and token refresh, repositories, typed errors, cursor pagination and a read-only offline cache. It has no Flutter dependency, so it can be tested without the UI.
- **Generated transport layer.** The Dart API client is generated from the server's OpenAPI specification. A change to the contract shows up as a compile-time difference, not a runtime surprise.
- **Offline behavior.** Previously loaded data can be read offline. Writes require a connection, which avoids conflict resolution for actions that other people depend on, such as applications and owner decisions.
- **Localization.** The API uses stable English codes for every enumeration, and the client maps them to Hebrew labels.

## API

- **Versioned REST** under `/api/v1`. Within a version, only backward-compatible changes are allowed: new optional fields, endpoints, enum values and error codes. Clients are required to tolerate unknown values.
- **One error envelope** (`{"error": {"code", "message", "details"}}`) with stable codes, each documented per endpoint. Clients branch on the code, never on the message text.
- **Short-lived access tokens with rotating refresh tokens.**
- **Privacy by default.** Exact addresses, contact details and internal scores and weights are never sent until the product rules allow it. For example, contact details are revealed only after a mutual match, and social paths return relation types, not weights.

## Domain services

Each business area is a separate service: eligibility, hard filters and scoring, the social graph, ranking and Top 3, learning, applications, invitations, the apartment lifecycle, notifications and storage. The eligibility rules are shared, so the feed, Top 3 candidate generation and the MILP itself apply exactly the same filters.

## Persistence

- **SQLModel on SQLite** in WAL mode, with **Alembic** migrations. Migrations are tested in both directions, and a drift check confirms that the models match the schema.
- **Unit of work.** A multi-step write commits or rolls back as one transaction, and read sessions are read-only. Concurrency tests cover competing writes to shared resources: rooms, roommate moves, friendships, ownership transfers and the Top 3 run.
- **Versioned configuration.** Scoring, feature, dataset, model and rollout configurations each carry a version, and the versions in force are stored with every impression, training run and optimization run. Any served result can be traced back to the exact rules that produced it.

## Background worker

A separate process, built on APScheduler, runs the scheduled jobs: the Top 3 optimization twice a day, nightly and weekly model training, retries for addresses and walking distances that failed because of the provider, expiry jobs, storage cleanup and maintenance.

- **Single active scheduler.** A lease stored in the database decides which worker owns the scheduler, so a restart or a second instance cannot double-run jobs.
- **Idempotent slots.** Each job run is recorded per time slot, and a slot that already succeeded is not executed again.
- **Long work outside transactions.** The MILP is built and solved without holding a database transaction open. The validated result is then published as one atomic snapshot.
- **Observable status.** Each run stores its lifecycle status and, for Top 3, its optimization quality and per-level solver statistics. A protected health endpoint reports worker liveness and job health.

## External services

- **Cloudflare R2 (images).** The bucket is private. The server issues presigned upload URLs, so image bytes never pass through the API. The database stores object references, and responses carry short-lived signed download URLs. The client strips location metadata before upload, and the server rejects GPS-tagged images. Unattached uploads are cleaned up by the worker.
- **Google Maps (addresses and distances).** Calls are made server-side only, so the key never reaches the app. The Geocoding API validates an owner's address at building level; weaker matches need the owner's confirmation or are refused. The Routes API computes walking time and distance to the nearest gate of each supported campus, and the result feeds the walking-distance criterion. Retries, timeouts and usage guards cover outages and limit cost. Coordinates and building numbers are not shown to seekers before a match.

## Deployment

- **Railway**, built from a Dockerfile, with a persistent volume for the database and health-checked deploys.
- **API and worker in one container, as two processes.** A Railway volume attaches to a single service, and both processes need the same SQLite file. The entrypoint runs migrations and starts both processes, and it exits if either process stops so that the platform restarts the whole container. The deployment runs exactly one replica.
- **Trade-off.** This keeps operations simple at pre-launch scale. The API and the worker are already independent processes that coordinate only through the database. Running them on separate machines would require moving to a client-server database; nothing in the process design would have to change.

**Status.** The backend is deployed on Railway as a pre-release environment with a seeded demo community. It has been verified end to end, including private image delivery through R2, Maps-backed address validation and walking-distance computation, and the scheduled worker. The iOS client is in pre-release device testing. There is no public launch, and no production traffic or performance figures are claimed.

## Testing approach

- Domain unit tests, including exact reproduction of reference scoring examples.
- Brute-force cross-checks for the graph search, with mutation tests that confirm the checks would catch regressions.
- Contract tests: the committed OpenAPI snapshot must equal the document the code generates, every operation follows the versioning and error-envelope rules, and every error code observed in the test suite must be documented.
- Integration and concurrency tests for multi-step and contested writes.
- Migration tests (upgrade, downgrade and re-upgrade) and drift checks.
