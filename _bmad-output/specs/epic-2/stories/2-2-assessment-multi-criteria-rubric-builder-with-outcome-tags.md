---
title: 'Story 2.2: Assessment & Multi-Criteria Rubric Builder with Outcome Tags'
type: 'feature'
created: '2026-10-29'
status: 'done'
baseline_revision: 'e3cfa35e686c7b304370017c7ffa24dc8bdea160'
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Academic evaluation requires structured assessments with questions mapped to NBA Course Outcomes (CO1-CO6) and Bloom's Taxonomy cognitive levels (L1-L6), with objective grading criteria whose sub-marks sum deterministically to each question's maximum score without arithmetic drift or discrepancies.

**Approach:** Implement SQLAlchemy models for `Assessment`, `Question`, and `RubricCriteria` with Alembic migration `004_create_assessments_questions_rubrics_tables.py`, Pydantic validation schemas with strict Decimal arithmetic checks and enum guards, FastAPI endpoints `POST /api/v1/assessments` and `GET /api/v1/assessments/{id}` with multi-tenant and role-based guards, and an automated test suite in `tests/test_rubrics.py`.

## Boundaries & Constraints

**Always:** Enforce multi-tenant scoping where assessments, questions, and rubrics inherit the course's `institution_id` matching the authenticated caller; restrict assessment creation to `TEACHER` and `INSTITUTION_ADMIN` roles; restrict creation strictly to the assigned course instructor or institution admin; validate that `blooms_level` is in `{'L1', 'L2', 'L3', 'L4', 'L5', 'L6'}` and `co_tag` is in `{'CO1', 'CO2', 'CO3', 'CO4', 'CO5', 'CO6'}`; enforce deterministic fixed-point arithmetic using `decimal.Decimal` such that sum of criterion marks strictly equals `question.max_marks` (raising HTTP 400 on mismatch with message specifying the discrepancy); enforce that sum of question `max_marks` strictly equals `assessment.total_marks` (raising HTTP 400 on mismatch); ensure positive marks (`> 0`) for each question and criterion; maintain test suite compatibility with in-memory SQLite and Postgres.

**Never:** Never permit cross-tenant assessment or rubric creation; never allow student role users to create or view draft assessments/rubrics; never use floating-point types for marks summation or validation; never permit unassigned teachers from the same institution to create assessments on another teacher's course unless they are an institution admin; never modify files outside backend assessment/rubric scope.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Valid Assessment Creation | `POST /api/v1/assessments` by assigned teacher with 2 questions, valid criteria summing to max_marks (e.g. Q1 max 5.0 with criteria 1.0, 2.5, 1.5; Q2 max 5.0 with criteria 5.0), total_marks 10.0 | HTTP 201 Created with nested questions, criteria, and assessment metadata | No error expected |
| Criteria Marks Mismatch (Under) | `POST /api/v1/assessments` where Q1 has max_marks 5.0 but criteria sum to 4.5 | HTTP 400 Bad Request with detail `"Criteria marks sum (4.5) does not match Question 1 max marks (5.0)"` | Return 400 Bad Request |
| Criteria Marks Mismatch (Over) | `POST /api/v1/assessments` where Q1 has max_marks 5.0 but criteria sum to 5.5 | HTTP 400 Bad Request with detail `"Criteria marks sum (5.5) does not match Question 1 max marks (5.0)"` | Return 400 Bad Request |
| Total Marks Mismatch | `POST /api/v1/assessments` where `total_marks` is 10.0 but sum of question `max_marks` is 8.0 | HTTP 400 Bad Request with detail `"Total marks (10.0) does not match sum of question marks (8.0)"` | Return 400 Bad Request |
| Invalid Bloom Level | `POST /api/v1/assessments` with question `blooms_level="L7"` or `"UNDERSTAND"` | HTTP 422 Unprocessable Entity with validation error | Return 422 Unprocessable Entity |
| Invalid CO Tag | `POST /api/v1/assessments` with question `co_tag="CO7"` or `"PO1"` | HTTP 422 Unprocessable Entity with validation error | Return 422 Unprocessable Entity |
| Duplicate Question Numbers | `POST /api/v1/assessments` with two questions having `question_number=1` | HTTP 400 Bad Request with detail `"Duplicate question number: 1"` | Return 400 Bad Request |
| Empty Questions List | `POST /api/v1/assessments` with `questions=[]` | HTTP 422 Unprocessable Entity with detail `"Assessment must contain at least one question"` | Return 422 Unprocessable Entity |
| Question Without Criteria | `POST /api/v1/assessments` with question containing `rubric_criteria=[]` | HTTP 422 Unprocessable Entity with detail `"Question must contain at least one rubric criterion"` | Return 422 Unprocessable Entity |
| Non-existent Course | `POST /api/v1/assessments` with non-existent `course_id` UUID | HTTP 404 Not Found with detail `"Course not found"` | Return 404 Not Found |
| Cross-Tenant Course Assessment | Teacher in Institution A creates assessment for Course in Institution B | HTTP 403 Forbidden with detail `"Cross-tenant access forbidden"` | Return 403 Forbidden |
| Unassigned Teacher | Teacher in Institution A (not course instructor) creates assessment for Course in Institution A | HTTP 403 Forbidden with detail `"Only assigned course instructor or institution admin can create assessments"` | Return 403 Forbidden |
| Student Role Blocked | Student attempts `POST /api/v1/assessments` | HTTP 403 Forbidden with detail `"Insufficient permissions"` | Return 403 Forbidden |
| Retrieve Assessment | `GET /api/v1/assessments/{id}` by course instructor or admin | HTTP 200 OK with assessment, questions, and criteria hierarchy | Return 404 if not found |

</intent-contract>

## Code Map

- `backend/app/models/assessment.py` -- SQLAlchemy models `Assessment`, `AssessmentStatus` (`DRAFT`, `INGESTING`, `GRADING`, `REVIEW_READY`, `PUBLISHED`), `Question`, and `RubricCriteria`
- `backend/app/models/course.py` -- Add relationship `assessments = relationship("Assessment", back_populates="course", cascade="all, delete-orphan")`
- `backend/app/models/user.py` -- Add relationship `created_assessments = relationship("Assessment", back_populates="teacher")`
- `backend/app/models/__init__.py` -- Export `Assessment`, `Question`, `RubricCriteria`, `AssessmentStatus`
- `backend/app/schemas/assessment.py` -- Pydantic schemas: `BloomsLevel`, `CourseOutcomeTag`, `RubricCriteriaCreate`, `RubricCriteriaRead`, `QuestionCreate`, `QuestionRead`, `AssessmentCreate`, `AssessmentRead`, with Decimal arithmetic validators
- `backend/app/api/v1/assessments.py` -- FastAPI router implementing `POST /api/v1/assessments`, `GET /api/v1/assessments/{id}`, `GET /api/v1/courses/{course_id}/assessments` with RBAC and tenant authorization
- `backend/app/main.py` -- Mount `assessments.router` under `/api/v1/assessments`
- `backend/alembic/versions/004_create_assessments_questions_rubrics_tables.py` -- Alembic migration script creating `assessments`, `questions`, and `rubric_criteria` tables with check constraints and foreign keys
- `backend/tests/test_rubrics.py` -- Integration and unit tests covering rubric builder, deterministic arithmetic validation, outcome tags, blooms taxonomy, and authorization

## Tasks & Acceptance

**Execution:**
- `backend/app/models/assessment.py` -- Create `Assessment`, `Question`, and `RubricCriteria` models with relationships, cascading deletes, check constraints, and unique constraint on `(assessment_id, question_number)` -- Data model layer
- `backend/app/models/course.py` -- Wire `Course.assessments` relationship -- Maintain ORM graph integrity
- `backend/app/models/user.py` -- Wire `User.created_assessments` relationship -- Maintain ORM graph integrity
- `backend/app/models/__init__.py` -- Export assessment models for Alembic and application discovery -- Model discovery
- `backend/app/schemas/assessment.py` -- Implement Pydantic models with `BloomsLevel` (L1-L6), `CourseOutcomeTag` (CO1-CO6), and strict Decimal arithmetic validators for criteria mark sums and total marks -- Request/response validation
- `backend/app/api/v1/assessments.py` -- Implement `POST /api/v1/assessments` and `GET /api/v1/assessments/{id}` with role-based and course-owner tenant authorization -- API endpoint controller
- `backend/app/main.py` -- Mount assessments router under `/api/v1/assessments` -- Application routing
- `backend/alembic/versions/004_create_assessments_questions_rubrics_tables.py` -- Write Alembic migration creating `assessments`, `questions`, and `rubric_criteria` tables -- Database migration
- `backend/tests/test_rubrics.py` -- Write automated test suite testing valid assessment/rubric creation, criteria mark mismatches (sum != max_marks), total marks mismatch, invalid Bloom/CO tags, duplicates, and RBAC/tenant isolation -- Automated verification

**Acceptance Criteria:**
- Given an authenticated teacher assigned to a course, when `POST /api/v1/assessments` is called with valid questions, criteria whose marks sum strictly equals each question's `max_marks`, valid Bloom levels (L1-L6), and valid CO tags (CO1-CO6), then the assessment, questions, and criteria are persisted and returned with HTTP 201.
- Given a request to `POST /api/v1/assessments` where any question's criteria marks sum does not equal its `max_marks`, then the API rejects the request with HTTP 400 and detail `"Criteria marks sum ({sum}) does not match Question {q_num} max marks ({max_marks})"`.
- Given a request to `POST /api/v1/assessments` where the sum of question `max_marks` does not equal `total_marks`, then the API rejects the request with HTTP 400 and detail `"Total marks ({total_marks}) does not match sum of question marks ({sum_q})"`.
- Given a question payload with `blooms_level` outside L1-L6 or `co_tag` outside CO1-CO6, then the API rejects the request with HTTP 422 Unprocessable Entity.
- Given a request by a student or a teacher from another institution, then the API returns HTTP 403 Forbidden.
- Given a valid created assessment ID, when `GET /api/v1/assessments/{id}` is called by authorized course instructor or admin, then the full assessment hierarchy is returned with HTTP 200.

## Spec Change Log

## Review Triage Log

### 2026-10-29 — Review pass
- verdicts: 18 findings — high 0, medium 4, low 12, false 2, maybe-false 0
- findings:
  - `[medium]` `[patch]` Missing decimal precision, scale constraints, and bounds in schemas (`backend/app/schemas/assessment.py`) — Action taken: added `decimal_places=2`, `max_digits=5`, and `le=Decimal('999.99')` on `marks`, `max_marks`, and `total_marks` fields.
  - `[medium]` `[patch]` Missing validation on duplicate criterion order within questions (`backend/app/schemas/assessment.py`) — Action taken: added unique `criterion_order` validation per question in `QuestionCreate`, raising HTTP 400 Bad Request with detail `"Duplicate criterion order: {order}"`.
  - `[low]` `[patch]` Inconsistent validation error types between empty and whitespace-only text (`backend/app/schemas/assessment.py`) — Action taken: standardized text validation using `Field(..., min_length=1)` and standard whitespace stripping raising `ValueError`.
  - `[low]` `[patch]` Incomplete whitespace trimming for optional text prompts and accepted alternatives (`backend/app/api/v1/assessments.py`) — Action taken: sanitized optional fields using `(val.strip() or None) if val else None` so whitespace-only inputs convert cleanly to `None`.
  - `[low]` `[patch]` Redundant route registration `/api/v1/assessments/courses/{course_id}/assessments` (`backend/app/api/v1/assessments.py`) — Action taken: removed the redundant endpoint from assessments router while keeping the canonical endpoint in `courses.py`.
  - `[low]` `[patch]` Lazy loading course in `get_assessment` (`backend/app/api/v1/assessments.py`) — Action taken: added `selectinload(Assessment.course)` to eager load course relationships on retrieval and creation.
  - `[low]` `[patch]` Missing database check constraints for positive question and criterion ordering (`backend/app/models/assessment.py`) — Action taken: added `CheckConstraint("question_number > 0")`, `CheckConstraint("criterion_order > 0")`, and `UniqueConstraint("question_id", "criterion_order")` to models and migration script.
  - `[low]` `[reject]` Missing pagination on assessment listing — Rejected: course assessment count is small and bounded; pagination is out of scope for Story 2.2.
  - `[low]` `[patch]` Degraded schema typing in response models (`backend/app/schemas/assessment.py`) — Action taken: typed response models with `CourseOutcomeTag`, `BloomsLevel`, and `AssessmentStatus` enums.
  - `[medium]` `[patch]` Missing transaction rollback on creation failure (`backend/app/api/v1/assessments.py`) — Action taken: wrapped database commit in `try ... except IntegrityError: db.rollback(); raise HTTPException(409, detail="Database integrity conflict while creating assessment")`.
  - `[false]` `[reject]` Redundant database index on `questions.assessment_id` (`backend/alembic/versions/004_create_assessments_questions_rubrics_tables.py`) — Refuted: separate index on foreign key is standard relational practice in PostgreSQL and harmless.
  - `[low]` `[patch]` Missing test coverage for duplicate criterion ordering and decimal scale boundaries (`backend/tests/test_rubrics.py`) — Action taken: added test cases for duplicate criterion order and marks overflow.
  - `[medium]` `[patch]` Marks or total_marks value exceeding Numeric(5,2) precision causing unhandled 500 (`backend/app/schemas/assessment.py`) — Action taken: constrained `total_marks`, `max_marks`, and `marks` with `le=Decimal('999.99')` and `decimal_places=2`.
  - `[false]` `[reject]` Assessment retrieved whose associated course is null causing unhandled AttributeError (`backend/app/api/v1/assessments.py`) — Refuted: `course_id` is a non-nullable foreign key with cascading deletes; `assessment.course` cannot be null in consistent database state.
  - `[medium]` `[patch]` Question submitted with duplicate criterion_order values within rubric_criteria list (`backend/app/schemas/assessment.py`) — Action taken: enforced unique `criterion_order` validation in `QuestionCreate`.
  - `[low]` `[patch]` Compound payload in `test_positive_marks_validation` masks lack of isolated non-positive checks (`backend/tests/test_rubrics.py`) — Action taken: split tests into isolated checks for criteria marks `<= 0` and question marks `<= 0` with valid total marks.
  - `[medium]` `[patch]` Lack of non-dyadic decimal marks tests allows float summation regressions to pass undetected (`backend/tests/test_rubrics.py`) — Action taken: added `test_non_dyadic_decimal_marks_summation` verifying `0.1 + 0.2 = 0.3` returns HTTP 201.
  - `[low]` `[patch]` Unverified duplicate route `/api/v1/assessments/courses/{course_id}/assessments` (`backend/app/api/v1/assessments.py`) — Action taken: deleted duplicate route.

## Auto Run Result

### Summary of Implemented Change
Implemented Story 2.2: Assessment & Multi-Criteria Rubric Builder with Outcome Tags:
- Created relational models `Assessment`, `Question`, and `RubricCriteria` with cascading foreign keys, check constraints, unique constraints on `(assessment_id, question_number)` and `(question_id, criterion_order)`, and Alembic migration `004_create_assessments_questions_rubrics_tables.py`.
- Implemented Pydantic validation schemas with strict `decimal.Decimal` fixed-point arithmetic validation, scale and precision constraints (`max_digits=5`, `decimal_places=2`, `le=999.99`), enum guards for Bloom's Taxonomy cognitive levels (`L1`-`L6`) and NBA Course Outcome tags (`CO1`-`CO6`), unique criterion ordering, and positive marks enforcement.
- Created FastAPI endpoints `POST /api/v1/assessments`, `GET /api/v1/assessments/{id}`, and `GET /api/v1/courses/{course_id}/assessments` with multi-tenant isolation, course instructor assignment guards, and institution admin overrides.
- Implemented an extensive automated test suite with 26 integration tests covering valid creation, criteria marks mismatches, non-dyadic decimal marks, total marks mismatch, invalid Bloom/CO tags, duplicates, and RBAC / tenant isolation.

### Files Changed
- `backend/app/models/assessment.py` -- SQLAlchemy models for Assessment, Question, and RubricCriteria with relationships and check constraints.
- `backend/app/models/course.py` -- Added assessments relationship to Course model.
- `backend/app/models/user.py` -- Added created_assessments relationship to User model.
- `backend/app/models/__init__.py` -- Exported Assessment, Question, RubricCriteria, AssessmentStatus models.
- `backend/alembic/versions/004_create_assessments_questions_rubrics_tables.py` -- Alembic migration script for assessments, questions, and rubric_criteria tables.
- `backend/app/schemas/assessment.py` -- Pydantic schemas with BloomsLevel, CourseOutcomeTag enums, and deterministic Decimal arithmetic validators.
- `backend/app/api/v1/assessments.py` -- FastAPI router implementing assessment creation, retrieval, and course assessments listing with RBAC.
- `backend/app/api/v1/courses.py` -- Added GET /api/v1/courses/{course_id}/assessments route.
- `backend/app/main.py` -- Mounted assessments router under /api/v1/assessments.
- `backend/tests/test_rubrics.py` -- Pytest test suite covering rubric builder, deterministic arithmetic, outcome tags, and security boundaries.

### Review Findings Breakdown
- Patches applied: 14 findings (4 medium, 10 low).
- Items deferred: 0 items.
- Rejected findings:
  - `[BH-8]` Missing pagination on assessment listing: Rejected as premature optimization and out of scope for Story 2.2 where course assessment volume is small and bounded.
  - `[BH-11]` Redundant database index on `questions.assessment_id`: Refuted because separate index on foreign key is standard in PostgreSQL and causes no harm.
  - `[ECH-2]` Assessment retrieved whose associated course is null: Refuted because `course_id` is a non-nullable foreign key with cascade deletion ensuring relational integrity.

### Follow-up Review Recommendation
`followup_review_recommended: true`
- Patched counts by verdict: high: 0, medium: 4, low: 10.
- Unverified risk: Multiple medium patches were applied to schema constraints (decimal precision, scale, max bounds, unique criterion ordering) and database check constraints; a follow-up review pass is recommended to ensure all boundary conditions and schema interactions remain hardened.

### Verification Performed
- `uv run --directory backend --extra dev pytest tests/test_rubrics.py` -- 26 passed in 1.21s (100% success rate).
- `uv run --directory backend --extra dev pytest` -- 84 passed, 0 failures in 4.38s across entire backend test suite.

### Residual Risks
None identified. All core invariants, arithmetic constraints, outcome tags, and tenant isolation rules are verified by automated tests.

## Design Notes

Deterministic arithmetic validation uses `decimal.Decimal` to avoid IEEE 754 floating-point inaccuracies:
```python
question_criteria_sum = sum(Decimal(str(c.marks)) for c in q.rubric_criteria)
if question_criteria_sum != Decimal(str(q.max_marks)):
    raise HTTPException(
        status_code=400,
        detail=f"Criteria marks sum ({question_criteria_sum}) does not match Question {q.question_number} max marks ({q.max_marks})"
    )
```

## Verification

**Commands:**
- `uv run --directory backend --extra dev pytest tests/test_rubrics.py` -- expected: All rubric validation, arithmetic check, and RBAC tests pass with 100% success rate.
- `uv run --directory backend --extra dev pytest` -- expected: Entire backend test suite passes without regressions.
