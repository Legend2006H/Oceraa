# Epic 5 Context: Teacher Review, Approval & Audit History

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Build the split-screen evaluation workbench, keyboard-driven single-click overrides, immutable audit change logging, and batch finalization state transitions.

## Stories

- Story 5.1: Split-Screen Evaluation Workbench with Synchronized PDF Highlighting
- Story 5.2: Single-Click Overrides, Keyboard Shortcuts & Immutable Audit Logging
- Story 5.3: Batch Finalization & Provisional-to-Approved State Transition

## Requirements & Constraints

- Split-Screen Evaluation Workbench:
  - Responsive desktop layout: 55% PDF canvas viewport / 45% interactive rubric copilot card.
  - Synchronized highlighting: clicking an AI evidence explanation scrolls and highlights matching bounding box in sky-blue (`{colors.highlight-match}`).
  - High performance: zoom, pan, and page flip response time under 100ms.
  - PDF security: scanned answer booklets accessed strictly via short-lived (15-minute) pre-signed S3 URLs.
  - Route: `/teacher/assessments/{id}/grade/{booklet_id}`.
- Single-Click Overrides & Keyboard Ergonomics:
  - Keyboard navigation: `Space` approves booklet, `Tab` cycles criteria, `0–9` assigns marks, `→` navigates to next booklet.
  - Immediate visual badge transition: amber dashed (`badge-provisional`) to solid emerald (`badge-approved`).
  - Real-time deterministic score recalculation on mark override.
- Immutable Audit Logging:
  - Every score modification or override writes an append-only record to `mark_revision_audits`.
  - Captures `approved_mark_id`, `modifier_id`, `previous_score`, `new_score`, `change_reason`, and `timestamp`.
  - Update and delete permissions on `mark_revision_audits` are strictly revoked.
  - Database entities: `approved_marks` and `mark_revision_audits`.
- Batch Finalization:
  - Endpoint: `POST /api/v1/assessments/{id}/finalize-batch`.
  - Deterministic guard: blocks finalization if any booklet has unassigned scores, missing reviews, or unresolved triage flags.
  - Transitions assessment status from `GRADING` to `REVIEW_READY`.
  - Strictly restricted to authorized instructor / institution admin.
- Automated tests:
  - Frontend: Component render, highlight triggering, and keyboard shortcut event listeners (Vitest / RTL).
  - Backend: `tests/test_audit_logging.py` (immutable audit trails, score revisions) and `tests/test_batch_finalize.py` (blocking guards, state transitions).

## Technical Decisions

- Modular Monolith (FastAPI + SQLAlchemy + Alembic).
- Frontend: React + Vite + Tailwind CSS / shadcn-ui workbench.
- Strict data isolation: `approved_marks` becomes the single source of truth for finalized grades (`AD-3`).
- Deterministic arithmetic recalculation (`AD-4`).

## Cross-Story Dependencies

- Epic 5 depends on Epic 2 (Course & Rubric Models), Epic 3 (Booklet Segmentation & Storage), and Epic 4 (Provisional Judgments & Evidence).
- Story 5.2 depends on Story 5.1.
- Story 5.3 depends on Story 5.2.
