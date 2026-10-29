---
id: SPEC-epic-2
companions:
  - ../../planning-artifacts/architecture/architecture-oceraa-2026-10-29/ARCHITECTURE-SPINE.md
  - ../../implementation-artifacts/epic-2-context.md
sources:
  - ../../planning-artifacts/prds/prd-oceraa-2026-10-29/prd.md
  - ../../implementation-artifacts/epics-and-stories.md
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability — consult them only if you need narrative rationale or prose color this contract intentionally omits.

# Epic 2: Course, Assessment & Rubric Management

## Why

Continuous internal assessment requires structured course rosters and unambiguous, objective grading criteria. Course instructors need to define academic courses, enroll student cohorts via standard CSV exports, and build assessments whose question rubrics map directly to National Board of Accreditation (NBA) Course Outcomes and Bloom's Taxonomy cognitive levels while enforcing exact point balance across criteria.

## Capabilities

- **CAP-1**
  - **intent:** Teachers can define courses and enroll students via CSV roster ingestion with validation and duplicate roll number rejection.
  - **success:** `POST /api/v1/courses` creates course records scoped to the tenant institution; `POST /api/v1/courses/{id}/students/import-csv` parses roster CSVs, creates enrollments, and rejects malformed or duplicate rows with HTTP 422 row-level diagnostics.
- **CAP-2**
  - **intent:** Teachers can configure assessments with questions, criterion-level mark splits, Bloom taxonomy levels (L1-L6), and NBA Course Outcome tags (CO1-CO6).
  - **success:** `POST /api/v1/assessments` validates that the sum of rubric criteria marks strictly equals question maximum marks (returning HTTP 400 with mismatch details), and persists questions and criteria relational records.

## Constraints

- Modular monolith architecture following `ARCHITECTURE-SPINE.md` with FastAPI, SQLAlchemy, and Alembic.
- Strict multi-tenant isolation: courses, enrollments, and assessments are partitioned by `institution_id` with route guards.
- Deterministic arithmetic: criterion mark totals are validated in Python (`decimal.Decimal` / exact arithmetic checks) before committing to database.
- Bloom's Taxonomy validation: `blooms_level` restricted to `L1`, `L2`, `L3`, `L4`, `L5`, `L6`.
- Course Outcome validation: `co_tag` restricted to valid CO strings (e.g., `CO1`..`CO6`).
- Security & RBAC: Only teachers assigned to the course or institution admins can create/modify courses, rosters, assessments, and rubrics.
- Automated tests covering valid and invalid CSV imports and rubric mark mismatch validations.

## Non-goals

- PDF scanning, upload, or image pre-flight checks (scoped to Epic 3).
- Automated AI model evaluation and provisional grading (scoped to Epic 4).
- Student re-evaluation inquiry workflows or student portal UI (scoped to Epic 6).

## Success signal

- Teachers can create a course, bulk-import 60 students via CSV with zero unhandled errors, and define an assessment with multi-criteria rubrics passing strict arithmetic validation, supported by passing test suites.
