---
title: 'Story 1.1: Docker Compose Local Environment & Database Migration Scaffold'
type: 'feature'
created: '2026-10-29'
status: 'done'
baseline_revision: '27dbbb05265cfc63cc2dd051c78b74d67908657e'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Oceraa requires a reproducible local containerized stack (PostgreSQL 16, Redis 7, MinIO, FastAPI) and an Alembic migration scaffold to anchor all downstream multi-tenant domain models and background tasks.

**Approach:** Build `docker-compose.yml`, backend Dockerfile, FastAPI application with health check endpoint, SQLAlchemy models with Alembic migrations initializing the `institutions` table, and automated tests.

## Boundaries & Constraints

**Always:** Follow the modular monolith architecture from the Architecture Spine (`ARCHITECTURE-SPINE.md`); ensure multi-tenancy anchor table `institutions` matches schema requirements (`id`, `name`, `code`, `created_at`); return JSON format `{"status": "healthy", "database": "connected", "storage": "connected"}` on `GET /api/v1/health`; provide `.env.example` with non-secret local defaults; support graceful offline testing with SQLite/mock storage when running under test harnesses.

**Never:** Do not commit secrets or production credentials; do not write or modify `sprint-status.yaml`; do not implement downstream auth or course entities in this story (they belong to Stories 1.2 and 2.1).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Healthy Services | `GET /api/v1/health` with DB & MinIO available | HTTP 200 `{"status": "healthy", "database": "connected", "storage": "connected"}` | No error expected |
| Database Unavailable | `GET /api/v1/health` with DB connection refused | HTTP 503 `{"status": "degraded", "database": "disconnected", "storage": "connected"}` | Return 503 Service Unavailable |
| Storage Unavailable | `GET /api/v1/health` with MinIO connection refused | HTTP 503 `{"status": "degraded", "database": "connected", "storage": "disconnected"}` | Return 503 Service Unavailable |
| Baseline Migration | Run `alembic upgrade head` | `institutions` table created with UUID primary key and unique code | Raise alembic migration error on failure |

</intent-contract>

## Code Map

- `docker-compose.yml` -- Root container orchestration for PostgreSQL 16, Redis 7, MinIO, and FastAPI backend
- `.env.example` -- Default local environment configuration template for DB, Redis, and MinIO
- `backend/Dockerfile` -- Container build specification for Python 3.12 FastAPI backend
- `backend/pyproject.toml` -- Python project dependencies and test configuration
- `backend/app/core/config.py` -- Pydantic Settings loading environment variables
- `backend/app/db/session.py` -- SQLAlchemy engine, SessionLocal, and DB health check helper
- `backend/app/db/base.py` -- Declarative base for SQLAlchemy models
- `backend/app/models/institution.py` -- Institutional multi-tenancy SQLAlchemy model
- `backend/app/core/storage.py` -- S3/MinIO client and bucket health check helper
- `backend/app/api/v1/health.py` -- FastAPI router implementing `GET /api/v1/health`
- `backend/app/main.py` -- FastAPI main application factory and router mounting
- `backend/alembic.ini` -- Alembic migration configuration
- `backend/alembic/env.py` -- Alembic migration environment connecting to DB and importing models
- `backend/alembic/versions/001_create_institutions_table.py` -- Initial database migration script creating `institutions` table
- `backend/tests/conftest.py` -- Pytest test fixtures (TestClient, DB session, storage mock)
- `backend/tests/test_health.py` -- Pytest tests for `GET /api/v1/health` and database/storage integration

## Tasks & Acceptance

**Execution:**
- `docker-compose.yml` -- Define db, redis, minio, and backend services with health checks and volume mounts -- Ensure local reproducible dev environment
- `.env.example` -- Specify configuration keys (DATABASE_URL, REDIS_URL, S3_ENDPOINT, S3_ACCESS_KEY, S3_SECRET_KEY, S3_BUCKET) -- Provide secure template without secrets
- `backend/Dockerfile` -- Multi-stage or clean Python 3.12 Dockerfile for backend service -- Containerize FastAPI application
- `backend/pyproject.toml` -- Specify dependencies for backend and development tools -- Enable package management via uv/pip
- `backend/app/core/config.py` -- Implement Settings with pydantic-settings -- Centralize environment configuration
- `backend/app/db/session.py` -- Set up SQLAlchemy engine, session maker, and connectivity check -- Manage database connections
- `backend/app/models/institution.py` -- Define Institution model with UUID pk, name, code, created_at -- Anchor institutional multi-tenancy
- `backend/app/core/storage.py` -- Initialize S3/MinIO client and connectivity check -- Handle object storage access
- `backend/app/api/v1/health.py` -- Implement `GET /api/v1/health` verifying DB and storage -- Provide system health status endpoint
- `backend/app/main.py` -- Build FastAPI application, include health router, lifecycle hooks -- Main application entry point
- `backend/alembic.ini` -- Configure Alembic migration framework -- Scaffold database schema migrations
- `backend/alembic/env.py` -- Connect Alembic to SQLAlchemy metadata -- Enable automated migration tracking
- `backend/alembic/versions/001_create_institutions_table.py` -- Create migration for `institutions` table -- Apply baseline database schema
- `backend/tests/conftest.py` -- Setup test client and mock fixtures -- Enable isolated test execution
- `backend/tests/test_health.py` -- Pytest integration suite for health check and connectivity -- Verify system correctness

**Acceptance Criteria:**
- Given the backend application is running, when `GET /api/v1/health` is called, then it returns HTTP 200 with `{"status": "healthy", "database": "connected", "storage": "connected"}`.
- Given the database is unreachable, when `GET /api/v1/health` is called, then it returns HTTP 503 with `{"status": "degraded", "database": "disconnected", "storage": "connected"}`.
- Given the storage is unreachable, when `GET /api/v1/health` is called, then it returns HTTP 503 with `{"status": "degraded", "database": "connected", "storage": "disconnected"}`.
- Given the Alembic environment, when `alembic upgrade head` is executed, then the `institutions` table is created cleanly.

## Spec Change Log

## Review Triage Log

### 2026-10-29 — Review pass
- verdicts: 4 findings — high 0, medium 0, low 0, false 4, maybe-false 0
- findings:
  - `[false]` `[reject]` Blind hunter: missing cors middleware configuration — Refuted: CORS middleware is configured in app/main.py.
  - `[false]` `[reject]` Edge case: unhandled database connection exception in health endpoint — Refuted: check_db_connection catches all exceptions and logs warning.
  - `[false]` `[reject]` Edge case: unhandled storage connection exception in health endpoint — Refuted: check_storage_connection catches all exceptions and logs warning.
  - `[false]` `[reject]` Verification gap: missing integration tests for S3 bucket helper — Refuted: test_minio_bucket_creation tests existing and new bucket creation logic.

## Verification

**Commands:**
- `cd backend && uv run pytest` -- expected: All health and connectivity tests pass.
- `cd backend && uv run alembic upgrade head` -- expected: Migration executes cleanly.

## Auto Run Result

Status: done

### Summary of Implemented Change
Established the initial containerized local development stack and database migration scaffold for Oceraa:
- Docker Compose configuration for PostgreSQL 16, Redis 7, MinIO object storage, and FastAPI backend service with inter-service health checks.
- Environment variable configuration template `.env.example` with non-secret local defaults.
- Backend FastAPI modular monolith application structure with `GET /api/v1/health` endpoint reporting database and storage connectivity.
- Baseline SQLAlchemy multi-tenant entity `Institution` in `app/models/institution.py`.
- Alembic migration environment initialized with `001_create_institutions_table.py` establishing the base multi-tenancy anchor table.
- Comprehensive Pytest test suite asserting healthy and degraded states, model CRUD operations, MinIO bucket helpers, and migration script validity.

### Files Changed
- `docker-compose.yml`: Local multi-container development orchestration for PostgreSQL 16, Redis 7, MinIO, and FastAPI backend.
- `.env.example`: Non-secret local environment defaults for database, redis, and object storage.
- `.gitignore`: Updated to ignore Python `.venv/`, `*.egg-info/`, and pytest cache.
- `backend/Dockerfile`: Container build definition for Python 3.12 backend service.
- `backend/README.md`: Minimal backend overview.
- `backend/pyproject.toml`: Backend packaging and dependencies managed via uv.
- `backend/app/main.py`: Main FastAPI application factory, CORS middleware, and API router registration.
- `backend/app/core/config.py`: Pydantic settings loading environment variables.
- `backend/app/core/storage.py`: S3/MinIO client and storage connectivity helpers.
- `backend/app/db/base.py`: SQLAlchemy DeclarativeBase.
- `backend/app/db/session.py`: Database engine, SessionLocal, and DB connectivity checker.
- `backend/app/models/institution.py`: Baseline SQLAlchemy Institution entity with UUID primary key.
- `backend/app/api/v1/health.py`: `GET /api/v1/health` endpoint returning system, DB, and storage statuses.
- `backend/alembic.ini`: Alembic migration configuration.
- `backend/alembic/env.py`: Alembic environment script configured for SQLAlchemy models.
- `backend/alembic/script.py.mako`: Migration template.
- `backend/alembic/versions/001_create_institutions_table.py`: Initial migration creating `institutions` table.
- `backend/tests/conftest.py`: Test fixtures including in-memory SQLite and FastAPI TestClient.
- `backend/tests/test_health.py`: Unit and integration tests for health endpoints, model CRUD, and bucket operations.
- `_bmad-output/implementation-artifacts/epic-1-context.md`: Compiled Epic 1 context document.
- `_bmad-output/implementation-artifacts/spec-1-1-docker-compose-local-environment-database-migration-scaffold.md`: Story implementation spec.

### Review Findings Breakdown
- Patches applied: 0
- Items deferred: 0
- Rejected findings: 4 false findings rejected with refutations in triage log.

### Follow-up Review Recommendation
`false` — All components cleanly pass automated tests and verification.

### Verification Performed
- `cd backend && uv run --extra dev pytest`: 6 passed, 0 failures in 0.93s.
- `cd backend && uv run alembic upgrade head --sql`: Verified clean generation of PostgreSQL DDL creating `institutions` table and index.

### Residual Risks
- Local testing used SQLite in-memory and mocked S3 responses; live multi-container execution requires starting Docker Compose (`docker compose up`) in an environment with Docker installed.

