# Epic 1 Context: Foundation, Dev Environment & Authentication

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Establish the reproducible local containerized stack, database migrations, multi-tenant isolation, and JWT role-based access control.

## Stories

- Story 1.1: Docker Compose Local Environment & Database Migration Scaffold
- Story 1.2: Multi-Tenant RBAC & JWT Authentication

## Requirements & Constraints

- Provide a reproducible local containerized stack running PostgreSQL 16, Redis 7, MinIO (local S3), and a FastAPI backend service.
- Provide health-check endpoint `GET /api/v1/health` verifying database and MinIO storage connectivity.
- Provide Alembic migration environment initialized with the base `institutions` table for multi-tenant isolation.
- Fast boot time (<60 seconds on fresh clone) and clean `docker compose up` orchestration without errors.
- Environment variable configuration via `.env.example` with zero hardcoded production secrets.
- Integration tests asserting database connectivity and MinIO bucket creation via Pytest.

## Technical Decisions

- Architecture: Modular Monolith (FastAPI + SQLAlchemy + Alembic) running in Python 3.12.
- PostgreSQL 16: Base multi-tenancy anchor `institutions` table (`id UUID PRIMARY KEY DEFAULT gen_random_uuid()`, `name VARCHAR(255) NOT NULL`, `code VARCHAR(50) UNIQUE NOT NULL`, `created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()`).
- Redis 7: Cache and asynchronous task broker for background workers.
- MinIO: S3-compatible local object storage running on port 9000 (API) and 9001 (Console UI) with private buckets for scans.
- Health Check: `GET /api/v1/health` returning `200 OK` with JSON `{"status": "healthy", "database": "connected", "storage": "connected"}`.
- Pytest testing suite under `tests/test_health.py`.

## Cross-Story Dependencies

- Story 1.1 is the day-1 anchor for the entire project. Story 1.2 (Multi-Tenant RBAC & JWT Authentication) depends on Story 1.1's database schema, container stack, and Alembic migrations.
