# Epic 7 Context: Classroom Analytics & NBA Outcome Attainment

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Automate mandatory NBA/NAAC Course Outcome (CO) attainment spreadsheets and highlight cohort misconceptions and question difficulty distributions.

## Stories

- Story 7.1: Automated NBA/NAAC Course Outcome (CO) Excel Export Engine
- Story 7.2: Question Difficulty & Cohort Misconception Analytics Dashboard

## Requirements & Constraints

- Automated NBA/NAAC Course Outcome (CO) Excel Export Engine:
  - Endpoint: `GET /api/v1/assessments/{id}/export-nba`.
  - Generates audit-ready `.xlsx` workbook using `openpyxl`.
  - Maps question scores to `CO1`–`CO6` rubrics against institutional benchmarks (>= 60% = attained).
  - Class attainment percentages calculated with 100% precision matching NBA guidelines.
  - Role-based authorization: restricted strictly to course instructor and institution/department admin.
  - Formatted file download named `{course_code}_{assessment_title}_NBA_Attainment.xlsx`.
- Question Difficulty & Cohort Misconception Analytics Dashboard:
  - Endpoint: `GET /api/v1/assessments/{id}/analytics`.
  - Computes question average scores, difficulty index, and clusters deduction reasons across student cohort.
  - Aggregated cohort metrics contain no individual student PII.
  - Frontend dashboard displaying visual question performance distributions and recurring conceptual gaps.
- Automated tests:
  - Backend: `tests/test_nba_export.py` (validating Excel structure, formulas, and CO mappings) and `tests/test_analytics.py` (testing statistical metrics and deduction clustering).

## Technical Decisions

- Modular Monolith (FastAPI + SQLAlchemy + Alembic).
- `openpyxl` library for spreadsheet generation.
- Aggregated queries on `approved_marks` and `rubric_criteria`.
- Zero student PII in cohort analytics exports.

## Cross-Story Dependencies

- Epic 7 depends on Epic 2 (Course Rubrics & CO Mappings) and Epic 5 (Approved Marks & Finalization).
- Story 7.2 depends on Story 7.1.
