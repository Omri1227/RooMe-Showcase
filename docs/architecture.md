# System architecture

```mermaid
flowchart TB
    subgraph Client
      F[Flutter UI / Riverpod] --> R[Dart application core]
      R --> T[Generated OpenAPI client]
    end
    T --> API[FastAPI REST API]
    API --> S[Domain services]
    S --> L[Local ranking + social graph]
    S --> P[Persistence / unit of work]
    L --> P
    P --> DB[(SQLite / SQLModel)]
    W[Independent scheduled worker] --> M[Global optimizer]
    M --> DB
    W --> DB
```

## Client

Flutter presentation and Riverpod state management are separated from a pure-Dart application layer, which owns sessions, repositories, typed errors, pagination and read-only offline caching. The transport layer is generated from the versioned OpenAPI contract. Mutations require connectivity.

## Server

FastAPI exposes a versioned REST API. Domain services implement eligibility, matching, social relationships, applications and apartment lifecycle. SQLModel and Alembic support persistence and versioned schema migrations. A unit-of-work boundary keeps multi-step writes atomic; read sessions are read-only. Tests cover domain logic, contracts, integration and concurrent requests.

## Background processing

The independent APScheduler worker runs scheduled jobs including global recommendations. A database-backed lease coordinates ownership of the scheduler, and job-run tracking prevents duplicate successful executions of the same slot. Optimization happens outside a long database transaction; validated results are published atomically. Health checks and structured errors help distinguish service and job failures.

## Engineering practices

- Versioned OpenAPI contract and generated Dart transport models.
- Transactional persistence, migration checks and concurrency testing.
- Explicit optimization quality status, bounded solving and fallback.
- Access-controlled profile visibility and privacy-conscious caching.

The implementation uses SQLite; this document does not claim a distributed production database, verified production deployment or production traffic measurements.
