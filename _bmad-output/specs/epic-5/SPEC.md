---
id: SPEC-epic-5
companions:
  - ../../planning-artifacts/architecture/architecture-oceraa-2026-10-29/ARCHITECTURE-SPINE.md
  - ../../implementation-artifacts/epic-5-context.md
sources:
  - ../../planning-artifacts/prds/prd-oceraa-2026-10-29/prd.md
  - ../../implementation-artifacts/epics-and-stories.md
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability — consult them only if you need narrative rationale or prose color this contract intentionally omits.

# Epic 5: Teacher Review, Approval & Audit History

## Why

AI provisional scoring must never become an unverified authority. To maintain absolute pedagogical integrity and institutional trust, teachers require a high-throughput, low-friction evaluation workbench. By pairing synchronized PDF evidence highlighting with ergonomic single-key overrides, immutable revision audits, and strict batch finalization gates, Oceraa empowers teachers to rapidly review AI suggestions, exercise academic discretion, and produce an unassailable record of grading decisions.

## Capabilities

- **CAP-1**
  - **intent:** Teachers can inspect scanned student booklets alongside AI provisional rubric evaluations in a responsive split-screen workbench with synchronized evidence highlighting.
  - **success:** Opening `/teacher/assessments/{id}/grade/{booklet_id}` renders a 55/45 split view of the scanned booklet (via pre-signed S3 URL) and rubric card. Clicking an AI evidence explanation automatically navigates and highlights the corresponding bounding box on the PDF canvas with sub-100ms interaction latency.
- **CAP-2**
  - **intent:** Teachers can review and override marks using single-key shortcuts while every change is immutably recorded in an audit trail.
  - **success:** Keyboard commands (`Space` to approve, `Tab` to navigate, `0–9` to adjust marks, `→` for next booklet) execute instantaneously. Overriding a score transitions the badge from provisional to approved, recalculates totals deterministically, and writes an append-only entry to `mark_revision_audits` capturing old score, new score, evaluator, and timestamp.
- **CAP-3**
  - **intent:** Instructors can review the class summary and approve the batch to finalize grading once all submissions are validated.
  - **success:** `POST /api/v1/assessments/{id}/finalize-batch` verifies that all booklets have resolved scores and no pending diagram flags. If complete, it cleanly transitions the assessment status from `GRADING` to `REVIEW_READY`; otherwise, it returns a descriptive 400/422 blocking response specifying unresolved booklets.

## Constraints

- Modular monolith architecture following `ARCHITECTURE-SPINE.md` with FastAPI, SQLAlchemy, Alembic, and React frontend.
- Four-stage data isolation: `approved_marks` is isolated from internal `provisional_judgments` (`AD-3`).
- Immutability invariant: `mark_revision_audits` is strictly append-only; update/delete operations are denied.
- Access control: only authorized course instructors or institution admins can review, override, and finalize batch grades.
- Short-lived S3 access: scanned answer sheets are fetched using 15-minute expiring pre-signed URLs.

## Non-goals

- Direct student portal release and clarification workflow (scoped to Epic 6).
- Automated NBA/NAAC outcome attainment matrix export (scoped to Epic 7).
- Multi-evaluator blind double-grading reconciliation (scoped to Epic 8).

## Success signal

- A teacher reviews and approves 60 evaluated student booklets in under 45 minutes using keyboard navigation, with zero highlight desynchronization, instant deterministic mark updates, complete audit coverage on overrides, and successful batch transition to `REVIEW_READY`.
