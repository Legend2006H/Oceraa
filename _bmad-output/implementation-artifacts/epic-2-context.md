# Epic 2 Context: Course, Assessment & Rubric Management

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Allow teachers to create courses, import student rosters via CSV, and define multi-criteria exam rubrics with NBA Course Outcome (CO) tags and Bloom's taxonomy levels.

## Stories

- Story 2.1: Course Creation & Student CSV Roster Ingestion
- Story 2.2: Assessment & Multi-Criteria Rubric Builder with Outcome Tags

## Requirements & Constraints

- Teachers can create courses scoped to their institution: `POST /api/v1/courses`
- Teachers can upload student rosters via CSV: `POST /api/v1/courses/{id}/students/import-csv`
  - CSV format: `Roll_Number, Full_Name, Email`
  - Enforce duplicate roll number detection within the course
  - Automatically create or link student users and create `enrollments` records
  - Return HTTP 422 Unprocessable Entity with row-level error details for invalid rows
- Assessments creation with questions and multi-criteria rubrics: `POST /api/v1/assessments`
  - Tables: courses, enrollments, assessments, questions, rubric_criteria
  - Deterministic arithmetic check: sum of criterion marks must strictly equal `question.max_marks` (return 400 Bad Request on mismatch)
  - Enforce Bloom's Taxonomy classification (`L1` to `L6`) and `co_tag` (`CO1` to `CO6`) per question
- Multi-tenancy: All entities partition by `institution_id` and restrict access to authorized teachers/admins.
- Automated tests: `tests/test_roster_import.py` and `tests/test_rubrics.py`

## Technical Decisions

- Architecture: Modular Monolith (FastAPI + SQLAlchemy + Alembic).
- SQLAlchemy models: Course, Enrollment, Assessment, Question, RubricCriteria.
- Decimal precision (`decimal.Decimal`) for marks validation.

## Cross-Story Dependencies

- Epic 2 depends on Epic 1 (Tenant Isolation, Users, Authentication, and Database Scaffold).
- Story 2.2 (Assessment & Rubric Builder) depends on Story 2.1 (Course Creation).
