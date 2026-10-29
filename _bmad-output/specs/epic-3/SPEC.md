---
id: SPEC-epic-3
companions:
  - ../../planning-artifacts/architecture/architecture-oceraa-2026-10-29/ARCHITECTURE-SPINE.md
  - ../../implementation-artifacts/epic-3-context.md
sources:
  - ../../planning-artifacts/prds/prd-oceraa-2026-10-29/prd.md
  - ../../implementation-artifacts/epics-and-stories.md
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability — consult them only if you need narrative rationale or prose color this contract intentionally omits.

# Epic 3: Secure Answer-Sheet Ingestion & Validation

## Why

Handwritten internal examinations produce hundreds of physical pages per class that must be scanned and ingested into the system reliably before evaluation can begin. Scanned batches often suffer from low resolution, rotated pages, password locks, or missing sheets. Oceraa requires a secure, chunked upload pipeline with fast pre-flight quality checks and automated segmentation into individual student booklets, flagging illegible or anomalous submissions for immediate visual triage.

## Capabilities

- **CAP-1**
  - **intent:** Teachers can upload large multi-page PDF scan batches with immediate pre-flight quality and resolution verification.
  - **success:** `POST /api/v1/assessments/{id}/upload-scans` accepts chunked uploads, stores files in encrypted private S3 storage under tenant prefixes, verifies minimum 150 DPI with PyMuPDF, rejects encrypted files, and returns HTTP 202 Accepted with a `job_id` in <3 seconds.
- **CAP-2**
  - **intent:** The ingestion pipeline asynchronously segments batch PDFs into student booklets and provides a visual triage API for irregularities.
  - **success:** Background tasks split batch PDFs into 4-page student booklets, flag misaligned or unreadable pages as `FLAGGED_UNREADABLE`, stream progress via Server-Sent Events (`/api/v1/jobs/{job_id}/stream`), and support booklet realignment via `PATCH /api/v1/booklets/{id}/realign`.

## Constraints

- Modular monolith architecture following `ARCHITECTURE-SPINE.md` with FastAPI, SQLAlchemy, and Alembic.
- Strict multi-tenant isolation: storage paths and database records are partitioned by `institution_id`.
- Pre-flight validation enforces >= 150 DPI resolution and rejects encrypted/password-protected PDFs.
- Non-blocking ingestion: long-running PDF segmentation executes asynchronously, publishing real-time SSE progress events.
- Security: Scanned answer sheets are stored in private S3/MinIO buckets with no public access; access requires short-lived pre-signed URLs.
- Automated tests covering valid uploads, low-DPI rejection, encrypted PDF rejection, and 4-page booklet splitting.

## Non-goals

- OCR question snippet extraction or multimodal vision model evaluation (scoped to Epic 4).
- Human grading workbench and rubric score adjustments (scoped to Epic 5).
- Student result publication and clarification inquiries (scoped to Epic 6).

## Success signal

- A 240-page scanned exam batch uploads in seconds, passes pre-flight validation, segments into 60 4-page student booklets in under 30 seconds, and surfaces any misaligned pages on the triage endpoint.
