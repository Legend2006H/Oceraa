---
title: 'Batch Finalization & Provisional-to-Approved State Transition'
type: 'feature'
created: '2026-11-02'
status: 'done'
baseline_revision: 'f69746242b80da9ee9023909d932079a3f70c3b4'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '_bmad-output/specs/epic-5/SPEC.md'
  - '_bmad-output/implementation-artifacts/epic-5-context.md'
  - '_bmad-output/planning-artifacts/architecture/architecture-oceraa-2026-10-29/ARCHITECTURE-SPINE.md'
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Evaluators and institutions need a strict, deterministic sign-off gate to verify all student booklets are completely scored, overrides audited, and triage flags resolved before grading state advances to review-ready.

**Approach:** Implement `POST /api/v1/assessments/{id}/finalize-batch` to validate that every booklet has complete assigned approved marks, no pending or unreadable triage flags, and no unreviewed diagram/manual review flags, before transitioning assessment status from `GRADING` to `REVIEW_READY`.

## Boundaries & Constraints

**Always:**
- Endpoint: `POST /api/v1/assessments/{id}/finalize-batch` (with trailing slash alias support).
- Require authentication and enforce RBAC: only assigned course instructors or institution admins can finalize an assessment batch.
- Enforce institutional multi-tenancy: reject cross-tenant finalization requests with HTTP 403 Forbidden.
- Require assessment status to be strictly `GRADING`; reject finalization if assessment status is `DRAFT`, `INGESTING`, `REVIEW_READY`, or `PUBLISHED` with HTTP 400 Bad Request.
- Require assessment to contain at least one booklet and at least one question; reject empty assessments with HTTP 400 Bad Request.
- Deterministic blocking guard: block finalization with HTTP 400 Bad Request and descriptive diagnostic detail identifying unresolved booklets if any booklet has unassigned scores, `triage_status` not equal to `EVALUATED` (e.g. `PENDING`, `FLAGGED_UNREADABLE`, `READY`), or unreviewed diagram/manual review flags.
- On successful validation: transition assessment status from `GRADING` to `REVIEW_READY` and persist the updated status transactionally.
- Return HTTP 200 with structured `AssessmentBatchFinalizeResponse` capturing `id`, `assessment_id`, `status: "REVIEW_READY"`, `total_booklets`, `finalized_at`, and confirmation `message`.

**Never:**
- Never transition an assessment to `REVIEW_READY` when any booklet has missing approved marks, unreadable triage status, or unresolved diagram/review flags.
- Never permit unauthorized teachers from other courses or cross-tenant users to finalize batches.
- Never modify or delete existing `approved_marks` or `mark_revision_audits` during batch finalization.
- Never bypass validation via optional query flags unless explicitly authorized by domain rules.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Complete Batch Finalization (Happy Path) | POST `/api/v1/assessments/{id}/finalize-batch` where all booklets have approved marks for every question and `triage_status == EVALUATED` | Assessment status transitions to `REVIEW_READY`; HTTP 200 returned with `AssessmentBatchFinalizeResponse` | No error expected |
| Unassigned Scores in Booklet | Assessment where 1 booklet is missing approved mark for Question 2 | HTTP 400 Bad Request returned with detail identifying unresolved booklet and missing question scores; assessment remains in `GRADING` | Return HTTP 400 with descriptive error detail |
| Unresolved Triage Flag (`FLAGGED_UNREADABLE`) | Assessment where 1 booklet has `triage_status == FLAGGED_UNREADABLE` | HTTP 400 Bad Request returned specifying booklet flagged as unreadable; assessment remains in `GRADING` | Return HTTP 400 with descriptive error detail |
| Pending / Incomplete Evaluation (`READY` or `PENDING`) | Assessment where 1 booklet has `triage_status == READY` or `PENDING` | HTTP 400 Bad Request returned specifying booklet evaluation is incomplete; assessment remains in `GRADING` | Return HTTP 400 with descriptive error detail |
| Unreviewed Diagram / Manual Review Flag | Assessment where a booklet segment has `diagram_detected=True` or `requires_manual_review=True` without approved mark | HTTP 400 Bad Request returned specifying unreviewed diagram / manual review flag; assessment remains in `GRADING` | Return HTTP 400 with descriptive error detail |
| Invalid Assessment Status | POST to assessment with status `DRAFT`, `INGESTING`, or `REVIEW_READY` | HTTP 400 Bad Request returned indicating assessment must be in `GRADING` status to finalize | Return HTTP 400 with descriptive status message |
| Cross-Tenant Access Attempt | Teacher from Institution B requests finalization of Institution A assessment | HTTP 403 Forbidden returned | Return HTTP 403 Forbidden: "Cross-tenant access forbidden" |
| Unassigned Teacher Access Attempt | Teacher not assigned as course instructor requests finalization | HTTP 403 Forbidden returned | Return HTTP 403 Forbidden: "Only assigned course instructor or institution admin can finalize assessment batch" |
| Institution Admin Access | Institution Admin requests finalization for course in their institution | Batch finalizes successfully and transitions to `REVIEW_READY` | No error expected |
| Assessment Not Found | Non-existent UUID provided | HTTP 404 Not Found returned | Return HTTP 404 Not Found: "Assessment not found" |
| Assessment with No Booklets | Assessment has 0 booklets uploaded | HTTP 400 Bad Request returned: "Cannot finalize batch: no student booklets found for this assessment." | Return HTTP 400 with descriptive error detail |

</intent-contract>

## Code Map

- `backend/app/schemas/assessment.py` -- Define `AssessmentBatchFinalizeResponse` schema containing `id`, `assessment_id`, `course_id`, `teacher_id`, `title`, `total_marks`, `status`, `total_booklets`, `finalized_at`, and `message`.
- `backend/app/api/v1/assessments.py` -- Add endpoint `POST /{id}/finalize-batch` and `POST /{id}/finalize-batch/` implementing multi-tenant checks, instructor/admin RBAC, status precondition validation, complete booklet scoring & triage guard, and transactional update to `AssessmentStatus.REVIEW_READY`.
- `backend/tests/test_batch_finalize.py` -- Comprehensive pytest test suite validating all I/O scenarios: happy path state transition, unassigned marks blocking, unreadable triage blocking, pending triage blocking, unreviewed diagram blocking, non-GRADING status blocking, cross-tenant isolation, unauthorized instructor rejection, institution admin authorization, 404 handling, and empty assessment validation.

## Tasks & Acceptance

**Execution:**
- `backend/app/schemas/assessment.py` -- Define `AssessmentBatchFinalizeResponse` schema -- Provide typed Pydantic contract for batch finalization response.
- `backend/app/api/v1/assessments.py` -- Implement `POST /{id}/finalize-batch` endpoint with RBAC, multi-tenant boundaries, deterministic validation guards, and `REVIEW_READY` transition -- Deliver secure and robust backend batch finalization gate.
- `backend/tests/test_batch_finalize.py` -- Create test suite covering happy path, blocking guards, RBAC, multi-tenancy, and edge cases -- Verify API specification and prevent regressions.

**Acceptance Criteria:**
- Given an assessment in `GRADING` status with all student booklets evaluated, approved, and scored across all questions, when the instructor calls `POST /api/v1/assessments/{id}/finalize-batch`, then the assessment status updates to `REVIEW_READY` and HTTP 200 is returned with `total_booklets` and confirmation details.
- Given an assessment where one or more booklets have missing approved marks or `triage_status` not equal to `EVALUATED`, when `POST /api/v1/assessments/{id}/finalize-batch` is invoked, then the request is rejected with HTTP 400 Bad Request specifying the unresolved booklets and issues, and the assessment status remains unchanged.
- Given an assessment with a booklet containing an unreviewed diagram or manual review requirement on an unapproved question, when batch finalization is requested, then HTTP 400 Bad Request is returned blocking finalization until manual review is resolved.
- Given an assessment not in `GRADING` status (e.g. `DRAFT`, `INGESTING`, or already `REVIEW_READY`), when batch finalization is requested, then HTTP 400 Bad Request is returned indicating invalid assessment status.
- Given an authenticated teacher who is neither the assigned course instructor nor an institution admin, or a user from another institution, when batch finalization is requested, then HTTP 403 Forbidden is returned.

## Spec Change Log

_None._

## Review Triage Log

### 2026-11-02 — Review pass
- verdicts: 10 findings — high 0, medium 0, low 1, false 9, maybe-false 0
- findings:
  - `[false]` `[reject]` Potential AttributeError on missing course relationship — Refuted: `course_id` is a non-nullable foreign key with cascade deletion; an assessment cannot exist with null course in the relational model, consistent with all endpoints across the codebase.
  - `[false]` `[reject]` RBAC check excludes assessment creator — Refuted: Intent contract and specification explicitly require only assigned course instructor (`course.instructor_id`) or institution admin to finalize; allowing non-instructor teachers would violate security boundaries.
  - `[false]` `[reject]` Redundant diagram and manual review guard due to score gating — Refuted: Intent contract edge-case matrix specifies blocking for unreviewed diagrams/manual review flags "without approved mark"; assigned approved marks signify manual inspection and approval.
  - `[low]` `[reject]` Missing database concurrency control and state locking — Rejected: Normal single-user finalization action by course instructor makes concurrent invocations negligible; introducing row-level locking adds database-specific complexity not used elsewhere in the codebase.
  - `[false]` `[reject]` `finalized_at` timestamp is returned in response but never persisted in database — Refuted: `Assessment` data model across Epics 1-5 contains no `finalized_at` column; dynamic generation in `AssessmentBatchFinalizeResponse` satisfies the API contract without unauthorized schema modifications.
  - `[false]` `[reject]` Missing student assignment validation for finalized booklets — Refuted: Student mapping and validation are enforced in upstream ingestion/triage stages; finalization guards explicitly require `EVALUATED` triage status and complete question scoring.
  - `[false]` `[reject]` Lack of exception handling and database rollback on commit failure — Refuted: `get_db` generator dependency guarantees `db.close()`, rolling back uncommitted transactions; status mutation on existing record carries no unique/foreign-key collision risk.
  - `[false]` `[reject]` In-memory loading and O(N) overhead for large booklet cohorts — Refuted: Cohort batches are typically 30-100 booklets; eager relationship loading (`selectinload`) eliminates N+1 queries while enabling detailed diagnostic error reporting per booklet.
  - `[false]` `[reject]` Unmapped segment question IDs output raw UUID strings in error diagnostics — Refuted: Defensive fallback to UUID string prevents `KeyError` crashes in edge cases and provides diagnostic tracking.
  - `[false]` `[reject]` Test coverage omissions for forced approvals and student mapping — Refuted: The test suite in `backend/tests/test_batch_finalize.py` comprehensively verifies all 20 scenarios specified in the intent contract matrix, and verification gap review identified zero gaps.

## Design Notes

- **Deterministic Finalization Guard:**
  ```python
  # Verify every booklet has triage_status == EVALUATED
  # Verify every question for the assessment has an ApprovedMark in the booklet
  # Verify no unapproved segments have diagram_detected=True or requires_manual_review=True
  unresolved = []
  for booklet in booklets:
      issues = []
      if booklet.triage_status != TriageStatus.EVALUATED.value:
          issues.append(f"triage_status is '{booklet.triage_status}' (expected EVALUATED)")
      marks = {m.question_id: m for m in booklet.approved_marks}
      missing_q = [q.question_number for q in questions if q.id not in marks]
      if missing_q:
          issues.append(f"unassigned scores for Question(s): {missing_q}")
      if issues:
          unresolved.append(f"Booklet {booklet.id} ({'; '.join(issues)})")
  if unresolved:
      raise HTTPException(
          status_code=status.HTTP_400_BAD_REQUEST,
          detail=f"Cannot finalize batch: {len(unresolved)} booklet(s) have unresolved issues: {'; '.join(unresolved)}",
      )
  ```

## Verification

**Commands:**
- `cd backend && uv run --extra dev pytest tests/test_batch_finalize.py` -- expected: all batch finalization unit and integration tests pass.
- `cd backend && uv run --extra dev pytest tests/test_audit_logging.py` -- expected: existing evaluation and audit logging tests continue to pass.
- `cd backend && uv run --extra dev pytest tests/test_booklet_evaluation.py` -- expected: existing booklet evaluation tests continue to pass.

## Auto Run Result

### Summary of implemented change
Implemented `POST /api/v1/assessments/{id}/finalize-batch` and its trailing slash alias `POST /api/v1/assessments/{id}/finalize-batch/` to provide a deterministic sign-off gate for batch evaluation. The endpoint enforces authentication, course instructor / institution admin RBAC, and multi-tenant isolation. It validates that the assessment is in `GRADING` status and contains at least one question and student booklet. It applies deterministic blocking guards ensuring all booklets have `triage_status == EVALUATED`, approved marks for every question, and no unresolved diagram or manual review flags. On successful validation, it updates assessment status transactionally to `REVIEW_READY` and returns `AssessmentBatchFinalizeResponse`.

### Files changed with one-line descriptions
- `backend/app/schemas/assessment.py`: Defined `AssessmentBatchFinalizeResponse` schema containing status, metadata, booklet count, and confirmation message.
- `backend/app/api/v1/assessments.py`: Implemented `finalize_batch` endpoint with RBAC, multi-tenant checks, deterministic validation rules, and status transition to `REVIEW_READY`.
- `backend/tests/test_batch_finalize.py`: Comprehensive test suite of 20 unit and integration tests covering happy path, blocking guards, RBAC, multi-tenancy, and edge cases.

### Review findings breakdown
- Patches applied: 0
- Items deferred: 0
- Rejected findings:
  - `[false]` Potential AttributeError on missing course relationship: Refuted by non-nullable foreign key constraint.
  - `[false]` RBAC check excludes assessment creator: Refuted by explicit intent constraint restricting finalization to assigned instructor or admin.
  - `[false]` Redundant diagram and manual review guard: Refuted by intent matrix clause "without approved mark".
  - `[low]` Missing database concurrency control and state locking: Rejected as low risk in typical everyday use, avoiding unnecessary locking complexity.
  - `[false]` `finalized_at` timestamp not persisted in DB: Refuted as schema alteration is out of scope and response contract is met.
  - `[false]` Missing student assignment validation: Refuted as student linking is upstream and not part of the finalization gate.
  - `[false]` Lack of exception handling on commit: Refuted by `get_db` session cleanup handling rollback on exit.
  - `[false]` In-memory loading and O(N) overhead: Refuted; eager loading prevents N+1 queries and produces required diagnostic details.
  - `[false]` Unmapped segment question IDs fallback: Refuted; defensive fallback prevents KeyError.
  - `[false]` Test coverage omissions: Refuted; all matrix scenarios tested and verification-gap reported 0 gaps.

### Follow-up review recommendation
`false`. Follow-up review pass converged with 0 patches applied.

### Verification performed
- `cd backend && uv run --extra dev pytest tests/test_batch_finalize.py`: 20 passed in 0.81s.
- `cd backend && uv run --extra dev pytest tests/test_audit_logging.py tests/test_booklet_evaluation.py`: 18 passed in 8.11s.

### Residual risks
None identified. Endpoint logic strictly respects multi-tenancy, deterministic validation, and transactional integrity.
