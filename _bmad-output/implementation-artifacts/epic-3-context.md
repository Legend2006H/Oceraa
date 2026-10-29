# Epic 3 Context: Secure Answer-Sheet Ingestion & Validation

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Enable high-volume PDF batch uploading, page quality and resolution pre-flight validation, and unreadable-page triage.

## Stories

- Story 3.1: Chunked Batch PDF S3 Upload with Pre-Flight Quality Check
- Story 3.2: Asynchronous Booklet Segmentation & Ingestion Triage Screen

## Requirements & Constraints

- Provide high-volume PDF batch upload: `POST /api/v1/assessments/{id}/upload-scans`
- Chunked file upload directly to private S3/MinIO storage with AES-256 encryption.
- PDF pre-flight checks using `PyMuPDF`:
  - Minimum 150 DPI resolution verification.
  - Page orientation check / auto-rotation.
  - Encryption / password-protection detection and rejection.
  - Returns `202 Accepted` with `job_id` under 3 seconds.
  - S3 path convention: `institutions/{inst_id}/assessments/{asmt_id}/batches/{job_id}.pdf`.
- Asynchronous booklet segmentation background worker:
  - Splits uploaded multi-page batch PDFs into 4-page student booklets (`booklets` table).
  - Flags irregular page counts or unreadable roll numbers with status `FLAGGED_UNREADABLE`.
  - Triage API: `GET /api/v1/assessments/{id}/triage` for misaligned booklet triage.
  - Reassignment endpoint: `PATCH /api/v1/booklets/{id}/realign`.
  - Real-time progress updates via Server-Sent Events: `GET /api/v1/jobs/{job_id}/stream`.
- Multi-tenancy: Booklet records are scoped strictly to the institution's enrolled student IDs.
- Automated tests: `tests/test_intake_preflight.py` and `tests/test_segmentation.py`.

## Technical Decisions

- Architecture: Modular Monolith (FastAPI + SQLAlchemy + Alembic) with background worker queue.
- PyMuPDF (`fitz`) for PDF inspection, rendering, and page extraction.
- MinIO/S3 private bucket storage with ephemeral pre-signed URLs.

## Cross-Story Dependencies

- Epic 3 depends on Epic 1 (Infrastructure & Authentication) and Epic 2 (Course & Assessment Rubric Models).
- Story 3.2 (Segmentation & Triage) depends on Story 3.1 (Chunked Batch PDF Upload).
