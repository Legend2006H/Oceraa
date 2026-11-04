---
id: SPEC-epic-8
companions:
  - ../../planning-artifacts/architecture/architecture-oceraa-2026-10-29/ARCHITECTURE-SPINE.md
  - ../../implementation-artifacts/epic-8-context.md
sources:
  - ../../planning-artifacts/prds/prd-oceraa-2026-10-29/prd.md
  - ../../implementation-artifacts/epics-and-stories.md
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability — consult them only if you need narrative rationale or prose color this contract intentionally omits.

# Epic 8: Classroom Integrations & Production Hardening

## Why

To support production departmental rollouts at scale across higher-education institutions, Oceraa requires deep integration with existing campus systems (ERP rosters), support for on-premise air-gapped GPU deployments to comply with strict institutional data residency policies, mobile camera scanning ingestion for lab environments without dedicated ADF scanners, and direct automated scorecard report delivery to student inboxes.

## Capabilities

- **CAP-1**
  - **intent:** Department admins can synchronize course rosters and student enrollments directly from campus ERP connectors (CollPoll, MasterSoft, Contineo).
  - **success:** `POST /api/v1/courses/{id}/sync-erp` ingests student records from external ERP formats, deduplicating records and updating `users` and `enrollments` tables.
- **CAP-2**
  - **intent:** Institutions with strict zero-cloud data policies can evaluate booklets locally via on-premise GPU inference servers.
  - **success:** Model gateway supports an on-premise OpenAI-compatible provider (vLLM / Ollama hosting Qwen2-VL) with zero external network transit.
- **CAP-3**
  - **intent:** Department technicians without high-speed ADF scanners can upload multi-image mobile camera captures to generate clean booklet records.
  - **success:** `POST /api/v1/intake/mobile-scan` processes multi-page image uploads, rectifies pages, and converts them into standard booklet PDFs in S3.
- **CAP-4**
  - **intent:** Students receive official PDF scorecards delivered directly to their college email upon assessment publication.
  - **success:** `POST /api/v1/assessments/{id}/send-reports` generates student summary scorecards and asynchronously delivers them with PDF attachments via the email service.

## Constraints

- Modular monolith architecture following `ARCHITECTURE-SPINE.md` with FastAPI, SQLAlchemy, Alembic, and Redis/ARQ workers.
- DPDP Act compliance: data minimization, institutional tenant isolation, and encryption in transit.
- Security: ERP sync and batch report delivery restricted strictly to authorized teachers and institution admins.
- Resilience: Async background processing for heavy operations (PDF rendering and email dispatch).

## Non-goals

- Full two-way bidirectional grading sync into third-party proprietary ERP databases.
- Real-time mobile OCR in the mobile browser (handled via backend processing).

## Success signal

- A department admin triggers ERP sync to import 60 students, evaluates papers via an on-premise model endpoint, and publishes results, triggering background delivery of scorecard PDFs to all students.
