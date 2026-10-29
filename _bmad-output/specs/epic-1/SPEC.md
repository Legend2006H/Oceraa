---
id: SPEC-epic-1
companions:
  - ../../planning-artifacts/architecture/architecture-oceraa-2026-10-29/ARCHITECTURE-SPINE.md
  - ../../implementation-artifacts/epic-1-context.md
sources:
  - ../../planning-artifacts/prds/prd-oceraa-2026-10-29/prd.md
  - ../../implementation-artifacts/epics-and-stories.md
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability — consult them only if you need narrative rationale or prose color this contract intentionally omits.

# Epic 1: Foundation, Dev Environment & Authentication

## Why

Oceraa requires a reproducible local containerized stack, database migration framework, and multi-tenant authentication system to anchor all downstream continuous internal assessment features. Without secure tenant isolation and reproducible infrastructure, multi-institutional grading, course rosters, and AI evaluation services cannot safely operate.

## Capabilities

- **CAP-1**
  - **intent:** Developers and system operators can run the complete local environment and database migration scaffold with containerized Postgres, Redis, MinIO, and FastAPI.
  - **success:** Health check `GET /api/v1/health` returns HTTP 200 with database and storage connectivity verified, and `alembic upgrade head` runs cleanly.
- **CAP-2**
  - **intent:** Institution administrators, teachers, and students can authenticate securely and operate strictly within institutional tenant boundaries.
  - **success:** `POST /api/v1/auth/login` issues scoped JWT tokens, unauthenticated access returns HTTP 401, and cross-tenant access returns HTTP 403.

## Constraints

- Modular monolith architecture following `ARCHITECTURE-SPINE.md` with FastAPI, SQLAlchemy, and Alembic.
- Multi-tenancy anchor table `institutions` partitions all downstream entity models by `institution_id`.
- Fast boot time (<60 seconds on fresh clone) and clean `docker compose up` orchestration without errors.
- Passwords hashed with bcrypt / Argon2 (salt factor >= 12); JWT access tokens signed with HMAC-SHA256.
- Strict route guards using `get_current_active_user` dependency enforcing tenant boundaries.
- No hardcoded secrets; `.env.example` provides non-secret local defaults.

## Non-goals

- Student roster CSV ingestion or course creation (scoped to Epic 2).
- Batch PDF scan upload or triage workflows (scoped to Epic 3).
- Direct AI model gateway and rubric evaluation prompts (scoped to Epic 4).

## Success signal

- The containerized environment boots cleanly, migration applies the base schema, and automated tests pass with 100% route-guard coverage on protected endpoints.
