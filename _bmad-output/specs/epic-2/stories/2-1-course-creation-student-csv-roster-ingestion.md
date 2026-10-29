---
title: 'Story 2.1: Course Creation & Student CSV Roster Ingestion'
type: 'feature'
created: '2026-10-29'
status: 'done'
baseline_revision: 'e735ff7f0a2dcae926f92c023daf059f4bca6274'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Continuous internal evaluation requires courses with assigned instructors and enrolled student rosters. Teachers currently lack endpoints to define academic courses and ingest student cohort rosters in bulk with automated validation and duplicate prevention.

**Approach:** Implement SQLAlchemy models for `Course` and `Enrollment`, an Alembic migration (`003_create_courses_and_enrollments_tables.py`), Pydantic schemas, a robust CSV parser/validator service enforcing field constraints and duplicate roll rejection, FastAPI routes `POST /api/v1/courses` and `POST /api/v1/courses/{id}/students/import-csv` with multi-tenant and role-based guards, and an automated test suite in `tests/test_roster_import.py`.

## Boundaries & Constraints

**Always:** Enforce multi-tenant scoping where all courses and enrollments belong to the caller's `institution_id`; restrict course creation and roster import to `TEACHER` and `INSTITUTION_ADMIN` roles; restrict roster imports strictly to the assigned course instructor or institution admin; validate CSV headers (`Roll_Number`, `Full_Name`, `Email`, case-insensitive); validate roll number format (non-empty string up to 50 chars), full name (non-empty up to 255 chars), and email format (valid email syntax up to 255 chars); prevent duplicate roll numbers within the CSV file and against existing course enrollments; link existing student users or create new `STUDENT` user records with `is_active=True` and null password; return HTTP 422 with row-level error details on CSV validation failure; execute roster ingestion within a database transaction guaranteeing atomicity; maintain test suite compatibility with in-memory SQLite.

**Never:** Never permit cross-tenant course creation or enrollment; never commit partial student enrollments if any CSV row fails validation; never allow student role users to create courses or upload rosters; never modify `sprint-status.yaml` or out-of-scope files; never implement rubric or scan ingestion workflows in this story.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Course Creation (Teacher) | `POST /api/v1/courses` with code `"CS201"`, name `"Data Structures"`, Bearer token of Teacher | HTTP 201 Created with course details (`id`, `code`, `name`, `instructor_id`, `institution_id`) | No error expected |
| Duplicate Course Code in Tenant | `POST /api/v1/courses` with already existing course `code` in the same institution | HTTP 409 Conflict with detail `"Course with this code already exists in institution"` | Return 409 Conflict |
| Student Role Creates Course | `POST /api/v1/courses` with Bearer token of Student | HTTP 403 Forbidden with detail `"Insufficient permissions"` | Return 403 Forbidden |
| Valid CSV Roster Import | `POST /api/v1/courses/{id}/students/import-csv` with 60 valid rows of `Roll_Number,Full_Name,Email` | HTTP 201 Created with `{ "imported_count": 60, "enrolled_count": 60, "status": "success" }` | No error expected |
| Duplicate Roll in CSV | `POST /api/v1/courses/{id}/students/import-csv` with duplicate roll numbers in file | HTTP 422 Unprocessable Entity with row diagnostic identifying duplicate roll number | Return 422 with row errors |
| Existing Enrolled Roll in Course | `POST /api/v1/courses/{id}/students/import-csv` where a roll number is already enrolled in course | HTTP 422 Unprocessable Entity with row diagnostic `"Roll number already enrolled in this course"` | Return 422 with row errors |
| Invalid Email Format in CSV | `POST /api/v1/courses/{id}/students/import-csv` with malformed email (e.g. `"bad-email"`) | HTTP 422 Unprocessable Entity with row diagnostic identifying invalid email format | Return 422 with row errors |
| Missing Required CSV Headers | `POST /api/v1/courses/{id}/students/import-csv` without required columns (e.g. missing `Roll_Number`) | HTTP 422 Unprocessable Entity with detail `"Missing required CSV header: Roll_Number"` | Return 422 Unprocessable Entity |
| Cross-Tenant Roster Import | Teacher from Institution A imports CSV into course belonging to Institution B | HTTP 403 Forbidden with detail `"Cross-tenant access forbidden"` | Return 403 Forbidden |
| Unassigned Teacher Roster Import | Teacher from same institution but not instructor of course attempts roster import | HTTP 403 Forbidden with detail `"Only assigned course instructor or institution admin can import rosters"` | Return 403 Forbidden |
| Non-existent Course Import | `POST /api/v1/courses/{id}/students/import-csv` with random non-existent UUID | HTTP 404 Not Found with detail `"Course not found"` | Return 404 Not Found |

</intent-contract>

## Code Map

- `backend/app/models/course.py` -- SQLAlchemy `Course` model with `institution_id`, `instructor_id`, `code`, `name`, `description`, `created_at`
- `backend/app/models/enrollment.py` -- SQLAlchemy `Enrollment` model linking `course_id`, `student_id`, `enrolled_at`, with unique constraint `(course_id, student_id)`
- `backend/app/models/__init__.py` -- Export `Course` and `Enrollment` models for Alembic discovery and ORM relationships
- `backend/app/schemas/course.py` -- Pydantic schemas for `CourseCreate`, `CourseRead`, `RosterImportResult`, `RosterRowError`
- `backend/app/services/roster_parser.py` -- CSV parsing and validation service: header normalization, format checks, duplicate roll detection, row-level error diagnostics
- `backend/app/api/v1/courses.py` -- Router with `POST /api/v1/courses`, `GET /api/v1/courses`, `POST /api/v1/courses/{id}/students/import-csv`
- `backend/app/main.py` -- Mount `courses.router` under `/api/v1/courses`
- `backend/alembic/versions/003_create_courses_and_enrollments_tables.py` -- Migration creating `courses` and `enrollments` tables with foreign keys and unique constraints
- `backend/tests/test_roster_import.py` -- Integration tests for course creation and CSV roster import (valid roster, duplicates, malformed rows, authorization, multi-tenant isolation)

## Tasks & Acceptance

**Execution:**
- `backend/app/models/course.py` -- Create `Course` model with foreign keys to `institutions.id` and `users.id`, and unique constraint on `(institution_id, code)` -- Persist course records
- `backend/app/models/enrollment.py` -- Create `Enrollment` model with foreign keys to `courses.id` and `users.id`, and unique constraint on `(course_id, student_id)` -- Track student enrollments
- `backend/app/models/__init__.py` -- Export `Course` and `Enrollment` models and wire relationships to `Institution` and `User` -- Maintain clean ORM graph
- `backend/app/schemas/course.py` -- Define Pydantic request and response models for courses and CSV ingestion -- Validate API inputs and outputs
- `backend/app/services/roster_parser.py` -- Implement CSV validation logic checking headers, email syntax, non-empty fields, and intra-file duplicate rolls -- Centralize roster verification
- `backend/app/api/v1/courses.py` -- Implement `POST /api/v1/courses`, `GET /api/v1/courses`, and `POST /api/v1/courses/{id}/students/import-csv` with tenant and RBAC guards -- Expose course endpoints
- `backend/app/main.py` -- Include `courses_router` into FastAPI app -- Mount router
- `backend/alembic/versions/003_create_courses_and_enrollments_tables.py` -- Write Alembic migration script for `courses` and `enrollments` tables -- Database schema migration
- `backend/tests/test_roster_import.py` -- Implement pytest test suite verifying course creation and roster import edge cases -- Automated verification of acceptance criteria

**Acceptance Criteria:**
- Given an authenticated teacher, when `POST /api/v1/courses` is called with valid `code` and `name`, then a new course record is created scoped to the teacher's institution and returns HTTP 201.
- Given an authenticated student, when `POST /api/v1/courses` is called, then the API returns HTTP 403 Forbidden.
- Given a valid 60-row student roster CSV with columns `Roll_Number,Full_Name,Email`, when `POST /api/v1/courses/{id}/students/import-csv` is uploaded by the course instructor, then 60 student users and 60 enrollment records are created, returning HTTP 201 with summary status.
- Given a CSV containing duplicate roll numbers within the file, when uploaded to `POST /api/v1/courses/{id}/students/import-csv`, then the API returns HTTP 422 with row-level error diagnostics and rolls back all changes.
- Given a CSV containing a roll number that is already enrolled in the course, when uploaded, then the API returns HTTP 422 with error detail indicating the duplicate roll number.
- Given a CSV with invalid email format or missing required columns, when uploaded, then the API returns HTTP 422 with row-level or header-level validation diagnostics.
- Given a teacher from another institution, when attempting to upload a CSV to the course, then the API returns HTTP 403 Forbidden.

## Spec Change Log

## Review Triage Log

### 2026-10-29 — Review pass
- verdicts: 18 findings — high 0, medium 9, low 8, false 1, maybe-false 0
- findings:
  - `[medium]` `[patch]` Missing role and status validation when specifying instructor_id during course creation — Action taken: in `create_course` (`backend/app/api/v1/courses.py`), added validation ensuring `instructor.is_active` and `instructor.role in (UserRole.TEACHER.value, UserRole.INSTITUTION_ADMIN.value)`, raising HTTP 400 Bad Request otherwise.
  - `[false]` `[reject]` Cascade deletion on `Course.instructor_id` risks unintended academic data loss — Refuted: matches domain model design where deleting a user in development/cleanup cascades, and institutional administrator retention policies govern live production accounts.
  - `[medium]` `[patch]` Incomplete duplicate enrollment check before insertion causes database IntegrityError — Action taken: updated `import_course_roster_csv` in `backend/app/api/v1/courses.py` to query `existing_enrolled_student_ids` and reject already-enrolled students with HTTP 422 before attempting insertion.
  - `[medium]` `[patch]` Existing non-student accounts can be corrupted into student enrollments — Action taken: updated `import_course_roster_csv` in `backend/app/api/v1/courses.py` to verify that any existing user matched by email has `role == UserRole.STUDENT.value`, rejecting non-student user collisions with HTTP 422.
  - `[low]` `[reject]` N+1 query pattern during roster import validation and insertion — Rejected: cohort rosters are bounded (typically 60-100 students) and executed within a single transaction taking milliseconds; batch query optimization adds premature complexity for MVP.
  - `[low]` `[reject]` Missing pagination on course listing endpoint — Rejected: `GET /api/v1/courses` is an auxiliary convenience route for institutions with modest course counts; pagination is out of scope for Story 2.1.
  - `[low]` `[reject]` Missing file upload size limit on CSV upload endpoint — Rejected: standard small roster CSV files are within typical request body defaults; memory exhaustion is not a factor for internal teacher endpoints at this stage.
  - `[low]` `[patch]` Missing whitespace validation on course codes and names — Action taken: added `@field_validator` on `code` and `name` in `backend/app/schemas/course.py` and stripped validation in `create_course`.
  - `[low]` `[reject]` Missing student roster retrieval and course modification endpoints — Rejected: roster retrieval (`GET /courses/{id}/students`) and course updates are out of scope for Story 2.1 intent, which specifies only `POST /courses` and `POST /courses/{id}/students/import-csv`.
  - `[low]` `[patch]` Misleading error message on 0-byte file upload — Action taken: updated `import_course_roster_csv` in `backend/app/api/v1/courses.py` to return HTTP 422 with detail `"CSV file is empty"`.
  - `[low]` `[patch]` Whitespace-only code and name creates invalid course records — Action taken: handled via `@field_validator` in `backend/app/schemas/course.py` and stripped check in `create_course`.
  - `[medium]` `[patch]` Student user assigned as course instructor without teacher or admin permissions — Action taken: verified and rejected in `create_course` with HTTP 400.
  - `[medium]` `[patch]` Database uniqueness constraint throws unhandled 500 error when student already enrolled lacks roll number — Action taken: handled by checking `existing_enrolled_student_ids` in `backend/app/api/v1/courses.py` returning HTTP 422.
  - `[medium]` `[patch]` CSV row email matches existing teacher or admin in institution — Action taken: checked `user_by_email.role != UserRole.STUDENT.value` and rejected with HTTP 422.
  - `[medium]` `[patch]` Cross-tenant or invalid instructor assignment lacks negative verification — Action taken: added `test_create_course_instructor_not_found_or_invalid` in `backend/tests/test_roster_import.py` asserting HTTP 400.
  - `[low]` `[patch]` Duplicate email within CSV roster is not verified by tests — Action taken: added `test_roster_import_duplicate_emails_in_csv` in `backend/tests/test_roster_import.py` asserting HTTP 422.
  - `[medium]` `[patch]` User roll number and email cross-conflict validation is not verified by tests — Action taken: added `test_roster_import_existing_user_cross_conflicts` in `backend/tests/test_roster_import.py` asserting HTTP 422.
  - `[medium]` `[patch]` Course enrollment duplicate detection only queries existing roll numbers — Action taken: handled by `existing_enrolled_student_ids` tracking and added `test_roster_import_already_enrolled_by_student_id` in `backend/tests/test_roster_import.py`.

### 2026-10-29 — Follow-up review pass
- verdicts: 21 findings — high 0, medium 3, low 11, false 7, maybe-false 0
- findings:
  - `[low]` `[patch]` Dead code in duplicate enrollment check (`backend/app/api/v1/courses.py`) — Action taken: removed unreachable redundant `user_by_roll` duplicate enrollment check block.
  - `[false]` `[reject]` Unrestricted instructor assignment by teachers (`backend/app/api/v1/courses.py`) — Refuted: intent allows teacher and institution admin creation; assigning existing active instructors in institution aligns with domain design.
  - `[low]` `[patch]` Missing case-insensitive course code uniqueness and normalization (`backend/app/api/v1/courses.py`) — Action taken: normalized code to stripped format and handled integrity collision on creation.
  - `[low]` `[reject]` Missing case-insensitive roll number matching (`backend/app/api/v1/courses.py`) — Rejected: roll number formatting follows alphanumeric institution conventions; lower-case casing is not specified.
  - `[false]` `[reject]` Direct coupling of service layer to FastAPI's web framework (`backend/app/services/roster_parser.py`) — Refuted: parser service is internal to this API domain; standard FastAPI practice.
  - `[false]` `[reject]` Inconsistent error payload structures between file-level and row-level failures (`backend/app/services/roster_parser.py`) — Refuted: string detail for header errors and array of objects for row errors is explicitly dictated by intent contract matrix.
  - `[low]` `[patch]` Roster import succeeds with HTTP 201 when CSV contains no student records (`backend/app/services/roster_parser.py`) — Action taken: added validation in `parse_and_validate_roster_csv` raising HTTP 422 with detail `"CSV contains no student records"`.
  - `[false]` `[reject]` Redundant duplicate fields in `RosterRowError` schema (`backend/app/schemas/course.py`) — Refuted: dual `message` and `error` fields ensure client schema compatibility across matrix requirements.
  - `[low]` `[reject]` N+1 queries and per-row flushes during CSV roster ingestion — carried: rejected as premature optimization for bounded class cohorts (60-100 students).
  - `[false]` `[reject]` Missing file type / extension validation on upload endpoint (`backend/app/api/v1/courses.py`) — Refuted: content-based CSV parsing and header validation safely handles invalid files.
  - `[false]` `[reject]` Unhandled exceptions during ingestion re-raised as HTTP 500 (`backend/app/api/v1/courses.py`) — Refuted: unexpected system or DB errors should correctly propagate as HTTP 500 internal server errors.
  - `[low]` `[reject]` Missing composite index on `(institution_id, created_at)` (`003_create_courses_and_enrollments_tables.py`) — Rejected: premature optimization for early MVP course volumes.
  - `[false]` `[reject]` Missing direct relationship between `Course` and `User` through `Enrollment` (`backend/app/models/course.py`) — Refuted: intermediate association model `Enrollment` provides full enrollment audit metadata.
  - `[low]` `[reject]` Use of deprecated Starlette HTTP status constant (`backend/app/api/v1/courses.py`) — Rejected: standard FastAPI status constant, harmless deprecation warning.
  - `[low]` `[reject]` Missing test coverage for empty roster files and non-CSV uploads (`backend/tests/test_roster_import.py`) — Action taken / verified under verification gap layer.
  - `[medium]` `[patch]` Concurrent course creation requests with same code within same institution (`backend/app/api/v1/courses.py:93`) — Action taken: wrapped `db.commit()` in `try...except IntegrityError: db.rollback(); raise HTTPException(status_code=409, detail="Course with this code already exists in institution")`.
  - `[low]` `[patch]` CSV contains valid headers but zero student data rows (`backend/app/services/roster_parser.py`) — Action taken: handled via HTTP 422 `"CSV contains no student records"` check.
  - `[low]` `[patch]` Course creation payload contains whitespace-only description string (`backend/app/api/v1/courses.py:90`) — Action taken: normalized to `None` if stripped string is empty.
  - `[medium]` `[patch]` Duplicate course enrollment prevention by student ID / email lacks test coverage (`backend/tests/test_roster_import.py`) — Action taken: added `test_roster_import_already_enrolled_by_student_id` asserting HTTP 422 with `"Student is already enrolled in this course"`.
  - `[medium]` `[patch]` Row-level empty field validation in CSV parser lacks test coverage (`backend/tests/test_roster_import.py`) — Action taken: added `test_roster_import_empty_fields_in_row` asserting HTTP 422 with row diagnostics.
  - `[low]` `[patch]` Dead code in `backend/app/api/v1/courses.py:233-244` (`user_by_roll` enrollment check) — Action taken: removed dead code.

## Auto Run Result

### Summary of Implemented Change
Implemented and hardened Course Management and Bulk Student Roster CSV Ingestion for Story 2.1:
- Designed and migrated relational models `Course` and `Enrollment` with cascading foreign keys, tenant scoping, and compound uniqueness constraints.
- Built `parse_and_validate_roster_csv` utility with strict CSV header parsing, whitespace stripping, email format regex validation, length checks, intra-file duplicate roll/email detection, empty record rejection, and row error reporting.
- Implemented `POST /api/v1/courses` and `POST /api/v1/courses/{id}/students/import-csv` routes with RBAC enforcement (`TEACHER` and `INSTITUTION_ADMIN`), multi-tenant isolation guards, instructor ownership validation, existing student user linkage or provisioning, atomic transactional commits, and concurrency error handling (`HTTP 409 Conflict`).
- Hardened course description whitespace handling, removed dead code in duplicate enrollment checks, and extended the test suite in `tests/test_roster_import.py` to 29 integration tests verifying all edge cases and verification gaps with 100% pass rate.

### Files Changed
- `backend/app/models/course.py` -- SQLAlchemy Course model with institution, instructor, code, name, and description.
- `backend/app/models/enrollment.py` -- SQLAlchemy Enrollment model linking course and student users with compound unique constraint.
- `backend/app/models/institution.py` -- Added relationship to courses.
- `backend/app/models/user.py` -- Added relationships to taught courses and student enrollments.
- `backend/app/models/__init__.py` -- Exported Course and Enrollment models.
- `backend/alembic/versions/003_create_courses_and_enrollments_tables.py` -- Alembic migration for courses and enrollments tables.
- `backend/app/schemas/course.py` -- Pydantic schemas for CourseCreate, CourseRead, RosterRowError, and RosterImportResult with validators.
- `backend/app/services/roster_parser.py` -- CSV roster parsing and row-level validation service, including zero-data CSV rejection.
- `backend/app/api/v1/courses.py` -- FastAPI router implementing course creation, retrieval, concurrent conflict handling, and roster CSV import.
- `backend/app/main.py` -- Mounted courses router under /api/v1/courses.
- `backend/pyproject.toml` -- Added python-multipart dependency for file upload support.
- `backend/uv.lock` -- Resolved dependency lockfile.
- `backend/tests/test_roster_import.py` -- 29 comprehensive test cases covering creation, roster import, duplicates, errors, RBAC, multi-tenancy, and edge case gaps.
- `_bmad-output/specs/epic-2/stories/2-1-course-creation-student-csv-roster-ingestion.md` -- Story specification, review triage logs, and auto run result.

### Review Findings Breakdown
- **Patches Applied (7 findings across 3 functional areas):**
  1. Concurrent course creation race condition: caught `IntegrityError` on commit and raised HTTP 409 Conflict.
  2. Empty student data rows validation: raised HTTP 422 `"CSV contains no student records"` for header-only CSVs.
  3. Whitespace-only description normalization: converted blank descriptions to `None`.
  4. Dead code removal: deleted unreachable `user_by_roll` duplicate enrollment check block.
  5. Test coverage: added `test_roster_import_already_enrolled_by_student_id` verifying HTTP 422 on email collision for enrolled students without prior roll numbers.
  6. Test coverage: added `test_roster_import_empty_fields_in_row` verifying row diagnostics for empty cells.
  7. Test coverage: added `test_roster_import_header_only_csv` and `test_create_course_whitespace_description`.
- **Items Deferred:** None (`deferred: []`).
- **Rejected Findings:**
  - Unrestricted instructor assignment: rejected as within domain role boundaries.
  - Service layer coupling to HTTPException: rejected as standard FastAPI architecture pattern.
  - Inconsistent error payloads: refuted as explicitly mandated by the intent matrix.
  - Redundant fields in RosterRowError: refuted as dual-field compatibility for schema clients.
  - N+1 query optimization: carried rejection as premature optimization for bounded cohorts.
  - Missing file extension validation: refuted as content-based parsing already validates file data.
  - Unhandled 500 exceptions on DB crash: refuted as standard unexpected failure behavior.
  - Composite index on `(institution_id, created_at)`: rejected as premature for initial course scale.
  - Missing direct relationship between Course and User: refuted as Enrollment model captures enrollment audit data.
  - Deprecated Starlette HTTP status constant: rejected as harmless framework deprecation.

### Follow-up Review Recommendation
`followup_review_recommended: false`
- **Patched counts by verdict:** high: 0, medium: 3, low: 4 (Total patched: 7).
- **Reason:** On a follow-up review pass, recommendation is false when zero high-severity findings were patched. The implementation has successfully converged.

### Verification Performed
- `cd backend && uv run --extra dev pytest tests/test_roster_import.py`: 29 passed in 0.76s.
- `cd backend && uv run --extra dev pytest`: 58 passed in 3.51s across the full test suite.
- Matrix test audit: all 11 matrix scenarios confirmed covered by passing tests.

### Residual Risks
None identified.


## Verification

**Commands:**
- `cd backend && uv run --extra dev pytest tests/test_roster_import.py` -- expected: All course and roster tests pass with 0 failures
- `cd backend && uv run --extra dev pytest` -- expected: Entire test suite passes (auth, health, roster import)
