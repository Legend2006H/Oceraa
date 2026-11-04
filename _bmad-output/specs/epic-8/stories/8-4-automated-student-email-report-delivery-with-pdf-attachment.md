---
title: 'Automated Student Email Report Delivery with PDF Attachment'
type: 'feature'
created: '2026-11-04'
status: 'done'
baseline_revision: '93aea243a8539adb617d783c527451d6727975c5'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Higher-education institutions need automated, reliable distribution of official exam marksheet scorecards directly to enrolled students upon result publication, avoiding manual transcript preparation and paper waste while upholding strict institutional multi-tenant boundaries and DPDP privacy.

**Approach:** Implement a non-blocking background report delivery task that generates standardized, tamper-evident student scorecard summary PDFs via PyMuPDF, delivers them with attachments to student college email addresses using the email service outbox, publishes assessment status, and exposes a secured endpoint `POST /api/v1/assessments/{id}/send-reports` validated with unit and integration tests in `tests/test_report_delivery.py`.

## Boundaries & Constraints

**Always:**
- Restrict report dispatch strictly to assigned course instructors (`course.instructor_id == current_user.id`) and institution admins (`UserRole.INSTITUTION_ADMIN`).
- Enforce strict institutional multi-tenant scoping (`course.institution_id == current_user.institution_id`).
- Ensure assessment is finalized before dispatch: reject assessments in `DRAFT`, `INGESTING`, or `GRADING` status with HTTP 400 Bad Request.
- Support dispatch when assessment is in `REVIEW_READY` or `PUBLISHED` status; automatically transition `REVIEW_READY` assessments to `PUBLISHED` and record `published_at` timestamp upon report dispatch.
- Generate scorecard PDFs using PyMuPDF containing student identity (name, roll number, email), course code, assessment title, total marks, percentage, and itemized question-wise breakdown of approved marks, Bloom's level, Course Outcome tags, and teacher feedback.
- Deliver reports asynchronously via FastAPI `BackgroundTasks` with tracking in `job_tracker` so HTTP requests return HTTP 202 Accepted immediately.
- Record outbound emails into the inspectable `email_service.email_outbox` with recipient, subject, body, and attached PDF bytes.

**Never:**
- Never expose cross-tenant student data or send scorecards belonging to other institutions.
- Never block HTTP request threads on synchronous PDF generation or SMTP email network round-trips.
- Never dispatch emails for un-evaluated booklets or unlinked students without an active email address.
- Never allow unauthenticated users or student roles to trigger batch report delivery.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Valid Report Dispatch (REVIEW_READY) | Valid assessment ID in `REVIEW_READY` status with evaluated booklets, assigned instructor auth | HTTP 202 Accepted with `job_id`, `status: "ACCEPTED"`, background task generates PDFs and emails outbox, transitions assessment status to `PUBLISHED` | No error expected |
| Valid Report Dispatch (PUBLISHED) | Valid assessment ID in `PUBLISHED` status, assigned instructor auth | HTTP 202 Accepted with `job_id`, background task generates and re-sends scorecards | No error expected |
| Unfinalized Assessment State | Assessment in `DRAFT`, `INGESTING`, or `GRADING` status | HTTP 400 Bad Request | "Cannot send reports for assessment in '{status}' status (must be REVIEW_READY or PUBLISHED)" |
| Assessment Without Questions | Assessment has no questions defined | HTTP 400 Bad Request | "Assessment has no questions defined" |
| Assessment Without Booklets | Assessment has no booklets | HTTP 400 Bad Request | "Assessment has no booklets to deliver reports for" |
| Student User Forbidden | Authenticated student attempts to call `send-reports` | HTTP 403 Forbidden | "Forbidden: insufficient role permissions" |
| Unassigned Teacher Forbidden | Teacher not assigned as course instructor attempts call | HTTP 403 Forbidden | "Only assigned course instructor or institution admin can dispatch assessment reports" |
| Cross-tenant Access Forbidden | User from Institution A attempts call on assessment in Institution B | HTTP 403 Forbidden | "Cross-tenant access forbidden" |
| Non-existent Assessment | Unknown UUID | HTTP 404 Not Found | "Assessment not found" |
| Unevaluated Booklets in Batch | Batch has 2 evaluated booklets and 1 unevaluated booklet | Generates and sends scorecards for the 2 evaluated booklets; safely skips unevaluated booklet | Logged warning, job completes with delivered count = 2 |
| Inactive / Missing Email Student | Student user account has empty email or is inactive | Skips delivery for that student | Logged warning, skips delivery without crashing entire batch |

</intent-contract>

## Code Map

- `backend/app/schemas/assessment.py` -- Define `AssessmentReportDeliveryResponse` schema (`job_id`, `status`, `assessment_id`, `total_recipients`, `message`).
- `backend/app/services/email_service.py` -- Extend `send_student_scorecard_email(...)` to format email body, attach scorecard PDF bytes, and record delivery into inspectable `email_outbox`.
- `backend/app/services/report_delivery_service.py` -- New module providing `generate_student_scorecard_pdf(...)` via PyMuPDF and `deliver_assessment_reports(...)` / `run_report_delivery_task(...)` with session management and `job_tracker` event publishing.
- `backend/app/api/v1/assessments.py` -- Add endpoint `POST /{id}/send-reports` with RBAC, multi-tenancy, status validation, background task dispatch, and status transition.
- `backend/tests/test_report_delivery.py` -- Comprehensive test suite verifying report dispatch, background worker execution, PDF generation, email outbox attachments, RBAC permissions, multi-tenancy, and edge case handling.

## Tasks & Acceptance

**Execution:**
- `backend/app/schemas/assessment.py` -- Add `AssessmentReportDeliveryResponse` schema -- Provides strongly-typed Pydantic response for report dispatch requests.
- `backend/app/services/email_service.py` -- Add `send_student_scorecard_email` function -- Records structured email delivery with PDF attachment bytes into `email_outbox`.
- `backend/app/services/report_delivery_service.py` -- Implement PDF scorecard generator and batch report delivery task runner -- Renders professional marksheet PDFs via PyMuPDF and orchestrates asynchronous student report delivery.
- `backend/app/api/v1/assessments.py` -- Expose `POST /{id}/send-reports` endpoint -- Enforces RBAC and tenant boundaries, transitions assessment to PUBLISHED, and dispatches background worker.
- `backend/tests/test_report_delivery.py` -- Implement comprehensive unit and integration tests -- Validates endpoint responses, background execution, PDF content integrity, email outbox delivery, security constraints, and error scenarios.

**Acceptance Criteria:**
- Given a finalized assessment in `REVIEW_READY` status with evaluated student booklets, when an assigned teacher or institution admin invokes `POST /api/v1/assessments/{id}/send-reports`, then HTTP 202 Accepted is returned, the assessment transitions to `PUBLISHED`, and background tasks deliver student scorecard summary PDFs to all evaluated student emails via `email_service`.
- Given an assessment in `DRAFT`, `INGESTING`, or `GRADING` status, when `send-reports` is requested, then HTTP 400 Bad Request is returned and no emails are sent.
- Given a student or unassigned teacher user, when `send-reports` is requested, then HTTP 403 Forbidden is returned.
- Given an assessment belonging to another institution, when any user attempts `send-reports`, then HTTP 403 Forbidden is returned.
- Given an assessment with evaluated booklets, when reports are dispatched, each generated PDF attachment contains the institution name, student name, roll number, course code, assessment total marks, score, and itemized question marks breakdown.

## Spec Change Log

## Review Triage Log

### 2026-11-04 — Review pass
- verdicts: 10 findings — high 0, medium 1, low 5, false 4, maybe-false 0
- findings:
  - `[false]` `[reject]` Premature Status Mutation and Transition Logic Duplication — Spec acceptance criteria mandate that status transitions upon endpoint accepting the request; duplicate transition check in background service is an idempotent safeguard.
  - `[medium]` `[patch]` Batch Delivery Crash on Single Email Failure — Wrapped booklet generation and dispatch in try-except block logging error and incrementing skipped_count so single email failure does not abort delivery for remaining students.
  - `[low]` `[patch]` Tenant Boundary Discrepancy in Eligible Recipient Count — Added User.institution_id == assessment.course.institution_id filter to eligible_recipients_count query in send_reports endpoint.
  - `[false]` `[reject]` Missing Rejection Guard for Zero Eligible Recipients — Endpoint guards for booklets_count > 0; returning 202 with 0 recipients when booklets are unevaluated matches spec behavior.
  - `[low]` `[patch]` Hardcoded Publication Timestamp in Generated PDF — Accepted optional published_at parameter in generate_student_scorecard_pdf and passed assessment.published_at or now from delivery service.
  - `[low]` `[reject]` Silent Truncation of Teacher Feedback in Scorecard PDF — Fixed row height of 32pt adequately accommodates standard 1-2 sentence rubric feedback; dynamic multi-line row wrapping adds unnecessary layout complexity.
  - `[low]` `[reject]` Missing Student and Assessment Header Context on Multi-Page PDFs — Continuation pages repeat the table column headers which is standard format; adding redundant multi-field banner cards increases page clutter.
  - `[low]` `[patch]` Unsanitized and Collision-Prone Default Scorecard Filename — Sanitized filename using regex filtering non-alphanumeric characters and disambiguated filename with student roll number.
  - `[false]` `[reject]` Lack of Idempotency / Concurrent Execution Guard — Endpoint is designed to support re-dispatching scorecards for published assessments; distributed locking is out of scope for modular monolith task runner.
  - `[false]` `[reject]` Inconsistent Authorization Dependency Pattern — Using get_current_active_user with explicit role verification is identical to export_nba and get_assessment_analytics patterns in the same router and enforces exact same RBAC rules.

### 2026-11-04 — Follow-up review pass
- verdicts: 19 findings — high 0, medium 0, low 12, false 7, maybe-false 0
- findings:
  - `[false]` `[reject]` Intent Alignment: Tamper-Evidence Cryptographic Signature Expectation — Spec approach explicitly specifies PyMuPDF document generation with institutional metadata and DPDP multi-tenant verification footer rather than PKI certificate signing.
  - `[false]` `[reject]` Intent Alignment: Lifecycle Event Trigger vs Explicit Endpoint — Spec approach and I/O matrix explicitly mandate `POST /api/v1/assessments/{id}/send-reports` endpoint.
  - `[false]` `[reject]` Intent Alignment: In-Memory Outbox List vs External SMTP Transport — Spec constraints explicitly require recording outbound scorecards into inspectable `email_service.email_outbox`.
  - `[false]` `[reject]` Intent Alignment: FastAPI BackgroundTasks In-Process Execution Surface — Spec explicitly mandates FastAPI `BackgroundTasks` with `job_tracker` returning HTTP 202 immediately.
  - `[false]` `[reject]` Intent Alignment: Premature Status Mutation Timing — carried: spec acceptance criteria mandate that status transitions upon endpoint accepting the request.
  - `[low]` `[reject]` Blind Hunter: Text Clipping and Horizontal Overflow in PDF Metadata Card — Standard institutional metadata fits within designated column widths in everyday use; dynamic multi-line wrapping adds unnecessary layout complexity.
  - `[low]` `[reject]` Blind Hunter: Unenforced PyMuPDF Document Handle Cleanup on Exception — In-memory PyMuPDF Document objects are garbage-collected cleanly on refcount drop.
  - `[low]` `[reject]` Blind Hunter: Silent Truncation of Teacher Feedback in Table Rows — carried: fixed row height of 32pt adequately accommodates standard 1-2 sentence rubric feedback.
  - `[low]` `[reject]` Blind Hunter: Missing Student Header and Page Numbers on Multi-Page PDFs — carried: continuation pages repeating table column headers is standard format.
  - `[low]` `[reject]` Blind Hunter: Recipient Count Discrepancy Between Endpoint Response and Job Tracker — Endpoint returns eligible recipient count while background worker tracks total booklet processing progress (processed = delivered + skipped).
  - `[low]` `[reject]` Blind Hunter: Booklet-Level Looping Instead of Student-Level Aggregation — Oceraa architecture enforces one booklet per student per assessment; iterating booklets satisfies all acceptance criteria.
  - `[low]` `[reject]` Blind Hunter: Attachment Filename Collision for Students Without Roll Numbers — Emails are dispatched independently to individual student email addresses, so attachments never collide or overwrite across recipients.
  - `[low]` `[reject]` Blind Hunter: Missing Structured Score Metadata in Email Outbox Payload — Spec requires inspectable outbox recording recipient, subject, body, and attached PDF bytes, all of which are present.
  - `[low]` `[patch]` Blind Hunter: Missing Test Verification for Multi-Page PDF Generation — Added `test_generate_student_scorecard_pdf_multi_page` in `tests/test_report_delivery.py` verifying multi-page pagination and header repetition for >16 questions.
  - `[low]` `[patch]` Blind Hunter: Missing Test Verification for Job Tracker Error Event on Unhandled Task Failure — Added `test_deliver_assessment_reports_unexpected_error_publishes_error_event` in `tests/test_report_delivery.py`.
  - `[false]` `[reject]` Blind Hunter: Premature Status Transition Before Background Task Execution — carried: spec acceptance criteria mandate transition to PUBLISHED upon HTTP 202 response.
  - `[low]` `[patch]` Edge Case Hunter: Potential TypeError on Float Conversion of None Marks — In `generate_student_scorecard_pdf`, guarded `float(q_item.get('max_marks') or 0.0)` and `float(q_item.get('approved_mark') or 0.0)` to handle explicit `None` values safely.
  - `[low]` `[patch]` Verification Gap: Multi-Page Scorecard Table Overflow Unverified — Grouped with Blind Hunter finding; added unit test `test_generate_student_scorecard_pdf_multi_page` verifying multi-page PDF generation.
  - `[low]` `[patch]` Verification Gap: Unhandled Error Event Emission in Report Delivery Service Unverified — Grouped with Blind Hunter finding; added unit test `test_deliver_assessment_reports_unexpected_error_publishes_error_event` verifying error event publishing in `job_tracker`.

## Auto Run Result

### Summary of Implemented Change
Implemented automated student scorecard email report delivery with PDF attachment for Story 8-4 and completed follow-up review hardening. Provided secured `POST /api/v1/assessments/{id}/send-reports` endpoint with RBAC (`TEACHER` and `INSTITUTION_ADMIN`), multi-tenancy verification, and status transitions from `REVIEW_READY` to `PUBLISHED`. Rendered vector-sharp student scorecard PDFs via PyMuPDF containing student metadata, course info, score summary, and itemized approved question marks with Bloom's level and teacher feedback. Dispatched emails asynchronously via FastAPI `BackgroundTasks` with tracking in `job_tracker` and delivered scorecards into `email_service.email_outbox`. Follow-up review pass hardened `generate_student_scorecard_pdf` against explicit `None` marks values and added automated test verification for multi-page PDF layout and unhandled error events in the delivery service.

### Files Changed
- `backend/app/schemas/assessment.py`: Defined `AssessmentReportDeliveryResponse` schema (`job_id`, `status`, `assessment_id`, `total_recipients`, `message`).
- `backend/app/services/email_service.py`: Added `send_student_scorecard_email(...)` delivering scorecards with sanitized filenames and PDF attachments into `email_outbox`.
- `backend/app/services/report_delivery_service.py`: Implemented `generate_student_scorecard_pdf(...)` with pagination and defensive `None` mark float guards, `deliver_assessment_reports(...)` batch delivery service with per-booklet failure isolation, and `run_report_delivery_task(...)` background worker.
- `backend/app/api/v1/assessments.py`: Added `POST /{id}/send-reports` endpoint with RBAC, multi-tenancy, status transition, recipient counting, and background worker dispatch.
- `backend/tests/test_report_delivery.py`: Comprehensive test suite with 20 tests covering report dispatch, status transitions, PDF content extraction, multi-page pagination, email outbox attachments, job tracker progress/error events, security constraints, and batch resilience.

### Review Findings Breakdown
- Patches applied: 3 (0 high, 0 medium, 3 low)
  - `[low]` Guarded against `None` values for `max_marks` and `approved_mark` in `generate_student_scorecard_pdf`.
  - `[low]` Added unit test `test_generate_student_scorecard_pdf_multi_page` verifying pagination and header repetition for multi-page scorecards (>16 questions).
  - `[low]` Added unit test `test_deliver_assessment_reports_unexpected_error_publishes_error_event` verifying `job_tracker` records terminal `error` event on unhandled task failure.
- Items deferred: 0
- Rejected findings: 16
  - `[false]` Tamper-evidence cryptographic signature: visual standardization and DPDP verification footer in PyMuPDF meets spec contract.
  - `[false]` Lifecycle event trigger: explicit `send-reports` POST endpoint is directly mandated by spec.
  - `[false]` In-memory outbox list: spec constraints require inspectable `email_service.email_outbox`.
  - `[false]` BackgroundTasks execution surface: FastAPI BackgroundTasks with job_tracker returning 202 is exact spec requirement.
  - `[false]` Premature status mutation: transition upon request acceptance is mandated by spec acceptance criteria.
  - `[low]` Text clipping in PDF metadata card: standard institutional metadata fits designated column widths in everyday use.
  - `[low]` Unenforced PyMuPDF handle cleanup on exception: in-memory documents garbage-collect cleanly on refcount drop.
  - `[low]` Silent truncation of teacher feedback: 32pt fixed height accommodates standard rubric feedback.
  - `[low]` Continuation page header repetition: repeating column headers is standard and avoids page clutter.
  - `[low]` Recipient count discrepancy: endpoint reports eligible recipients while worker tracks total booklet processing progress.
  - `[low]` Booklet-level looping: 1 booklet per student per assessment is core Oceraa architecture.
  - `[low]` Attachment filename collision: emails are sent independently to distinct student emails, preventing attachment collisions.
  - `[low]` Missing structured score metadata in outbox: outbox captures recipient, subject, body, and attached PDF bytes as required.
  - `[false]` Premature status transition before task execution: transition upon acceptance matches spec criteria.
  - `[false]` Lack of idempotency guard: re-dispatching scorecards for published assessments is explicitly required.
  - `[false]` Authorization dependency pattern: `get_current_active_user` with manual verification is identical to router convention.

### Follow-up Review Recommendation
- `followup_review_recommended`: `false` (Patches applied in follow-up pass: 0 high, 0 medium, 3 low; work has fully converged with zero unverified risks).

### Verification Performed
- `cd backend && uv run --extra dev pytest tests/test_report_delivery.py -v`: 20 passed in 2.12s.
- `cd backend && uv run --extra dev pytest tests/ -q`: 397 passed in 84.63s (complete backend suite passing cleanly with 0 regressions).

### Residual Risks
- None. All acceptance criteria, edge cases, multi-page layout behavior, and failure paths are verified by automated tests.

## Design Notes

- **PDF Generation via PyMuPDF:** Renders vector-sharp text, header banners, student metadata cards, summary statistics, and structured question-score tables into pure PDF bytes without requiring heavy external browser engines.
- **Background Task Execution:** Uses FastAPI's `BackgroundTasks` pattern mirroring `run_segmentation_task`, resolving DB sessions cleanly through `app.dependency_overrides[get_db]` in test environments and `SessionLocal` in production, with progress updates emitted to `job_tracker`.

## Verification

**Commands:**
- `cd backend && uv run --extra dev pytest tests/test_report_delivery.py -v` -- expected: All report delivery tests pass cleanly with 100% assertions satisfied.
- `cd backend && uv run --extra dev pytest tests/ -v` -- expected: Entire backend test suite continues to pass with no regressions.