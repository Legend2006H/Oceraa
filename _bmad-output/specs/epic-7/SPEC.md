---
id: SPEC-epic-7
companions:
  - ../../planning-artifacts/architecture/architecture-oceraa-2026-10-29/ARCHITECTURE-SPINE.md
  - ../../implementation-artifacts/epic-7-context.md
sources:
  - ../../planning-artifacts/prds/prd-oceraa-2026-10-29/prd.md
  - ../../implementation-artifacts/epics-and-stories.md
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability — consult them only if you need narrative rationale or prose color this contract intentionally omits.

# Epic 7: Classroom Analytics & NBA Outcome Attainment

## Why

Accreditation compliance (NBA / NAAC) requires faculty to calculate Course Outcome (CO) attainment across question rubrics manually using error-prone spreadsheets, consuming dozens of hours per semester. Automating this calculation directly from verified and approved evaluation marks guarantees zero arithmetic discrepancy while giving educators real-time insights into cohort misconceptions and question difficulty distributions.

## Capabilities

- **CAP-1**
  - **intent:** Instructors and department administrators can export audit-ready NBA/NAAC Course Outcome attainment spreadsheets with one click.
  - **success:** `GET /api/v1/assessments/{id}/export-nba` generates a formatted `.xlsx` workbook mapping question scores to CO1–CO6, evaluating attainment against institutional thresholds (>=60%), and calculating class attainment percentages with exact formula accuracy.
- **CAP-2**
  - **intent:** Educators can inspect cohort performance analytics, question difficulty indices, and clustered misconceptions to pinpoint conceptual gaps.
  - **success:** `GET /api/v1/assessments/{id}/analytics` computes question averages, difficulty indices, and clustered deduction reasons; frontend renders visual performance charts without student PII.

## Constraints

- Modular monolith architecture following `ARCHITECTURE-SPINE.md` with FastAPI, SQLAlchemy, Alembic, and React frontend.
- RBAC: Export and analytics restricted strictly to authorized course instructors and institution/department admins.
- Data privacy: Cohort analytics contain aggregated metrics with student PII completely scrubbed.
- Attainment formulas: Column calculations and thresholds must match official NBA/NAAC guidelines deterministically.
- File formatting: Exported file must be valid Microsoft Excel (`.xlsx`) generated via `openpyxl`.

## Non-goals

- Direct campus ERP sync (CollPoll, MasterSoft, Contineo) - deferred to Epic 8.
- On-premise air-gapped GPU inference - deferred to Epic 8.
- Automatic email dispatch of PDF reports to students - deferred to Epic 8.

## Success signal

- A teacher finalizes an assessment, clicks "Export NBA Attainment", downloads the `.xlsx` file, and opens it in Microsoft Excel with all CO percentages, formula references, and student rosters populated accurately without manual touch-up.
