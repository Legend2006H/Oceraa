# Epic 8 Context: Classroom Integrations & Production Hardening

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Provide institutional ERP roster synchronization, on-premise air-gapped inference capabilities, mobile technician scanning pipeline, and automated student scorecard email delivery.

## Stories

- Story 8.1: Campus ERP Roster Sync Integration
- Story 8.2: On-Premise Air-Gapped Model Inference Engine
- Story 8.3: Mobile Camera Scanning Companion Workflow
- Story 8.4: Automated Student Email Report Delivery with PDF Attachment

## Requirements & Constraints

- Campus ERP Roster Sync Integration:
  - Supports synchronization of student rosters, courses, and enrollments from campus ERPs (CollPoll / MasterSoft / Contineo).
  - Webhook and batch sync endpoints (`POST /api/v1/courses/{id}/sync-erp`).
  - Strict deduplication against existing `users` and `enrollments` tables.
- On-Premise Air-Gapped Model Inference Engine:
  - Local model gateway provider connecting to on-premise GPU endpoints (e.g., vLLM / Ollama hosting Qwen2-VL).
  - Enforces zero outbound network egress when `LOCAL_INFERENCE_ENDPOINT` is configured.
- Mobile Camera Scanning Companion Workflow:
  - Multi-image camera scan upload endpoint (`POST /api/v1/intake/mobile-scan`) for departmental lab technicians.
  - Assembles captured page photos into indexed PDF booklets stored in S3/MinIO.
- Automated Student Email Report Delivery with PDF Attachment:
  - Background batch delivery of finalized marksheet scorecard PDFs directly to enrolled student emails upon result publication (`POST /api/v1/assessments/{id}/send-reports`).
  - Non-blocking async dispatch with audit logging.
- Automated tests:
  - Backend: `tests/test_erp_sync.py`, `tests/test_local_inference.py`, `tests/test_mobile_scan.py`, and `tests/test_report_delivery.py`.

## Technical Decisions

- Modular Monolith (FastAPI + SQLAlchemy + Alembic).
- Pluggable provider in `app/evaluation/provider.py` for local OpenAI-compatible inference endpoints.
- Async worker tasks for batch email and mobile scan assembly.

## Cross-Story Dependencies

- Epic 8 builds on Epic 1 (Auth & Multi-tenancy), Epic 3 (Scan Intake), Epic 4 (Evaluation Gateway), Epic 5 (Approved Marks & Finalization), and Epic 6 (Student Portal & Email Service).
