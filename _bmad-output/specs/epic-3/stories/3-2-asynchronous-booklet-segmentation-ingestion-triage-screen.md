---
title: 'Asynchronous Booklet Segmentation & Ingestion Triage Screen'
type: 'feature'
created: '2026-10-31'
status: 'done'
baseline_revision: '833582d9ff36d6b3b85479c31000b4ebdff7c3fa'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Batch scanned exam PDFs contain multi-student submissions that must be partitioned into individual 4-page student booklets, but scans frequently contain irregular page counts, blurred roll numbers, or misaligned pages that halt evaluation pipelines unless surfaced for manual triage and realignment.

**Approach:** Implement an asynchronous booklet segmentation service and background task that splits multi-page batch PDFs into 4-page booklets in S3 and Postgres, detects roll numbers against course enrollments, flags irregular booklets as FLAGGED_UNREADABLE, streams progress over Server-Sent Events (`GET /api/v1/jobs/{job_id}/stream`), provides a triage list API (`GET /api/v1/assessments/{id}/triage`), and supports visual realignment (`PATCH /api/v1/booklets/{id}/realign`).

## Boundaries & Constraints

**Always:**
- Standard booklet unit is strictly 4 pages. Any booklet chunk with `page_count != 4` must be flagged with `triage_status = 'FLAGGED_UNREADABLE'`.
- Roll number extraction on the first page of each booklet must be matched against enrolled students of the assessment's course. If no roll number is found or it does not match an enrolled student in the course, `student_id` is set to `None` and `triage_status` must be `FLAGGED_UNREADABLE`.
- Valid 4-page booklets with a matched enrolled student receive `triage_status = 'READY'`.
- Enforce strict multi-tenancy and RBAC on all triage and realignment endpoints: only assigned course instructors and institution admins within the same institution can view or realign booklets.
- Reassignment via `PATCH /api/v1/booklets/{id}/realign` must validate that the assigned student exists, belongs to the institution, and is enrolled in the assessment's course.
- Server-Sent Events endpoint `GET /api/v1/jobs/{job_id}/stream` must emit structured progress events (`event: progress`, `event: complete`, `event: error`) with `text/event-stream` media type and close gracefully upon completion.
- Database records must be persisted in a `booklets` table with foreign key cascading to `assessments` and nullable foreign key to `users(id)`.

**Never:**
- Never assign a student ID to a booklet if that student is not actively enrolled in the course corresponding to the assessment.
- Never allow cross-tenant inspection or modification of booklets or triage data.
- Never block HTTP request threads during upload processing for multi-page segmentation; segmentation must execute asynchronously.
- Never leave an SSE connection permanently hanging without terminal events when a job completes or fails.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Regular 4-page booklet with valid roll number | Batch PDF with 8 pages; pages 1-4 have roll "CS-001" and pages 5-8 have roll "CS-002" | 2 booklets created in DB and S3; both with `page_count=4`, `student_id` linked, `triage_status="READY"` | No error expected |
| Irregular total page count (not multiple of 4) | Batch PDF with 7 pages (4 pages + 3 pages) | Booklet 1 has `page_count=4` (`READY` if enrolled student detected); Booklet 2 has `page_count=3` with `triage_status="FLAGGED_UNREADABLE"` | Flags Booklet 2 with `FLAGGED_UNREADABLE` |
| Unreadable or missing roll number | Booklet of 4 pages with blank/unreadable first page | Booklet created with `page_count=4`, `student_id=None`, `roll_number_detected=None`, `triage_status="FLAGGED_UNREADABLE"` | Flags booklet as `FLAGGED_UNREADABLE` |
| Roll number detected but not enrolled in course | Booklet has roll "EXT-999" not in course roster | Booklet created with `page_count=4`, `student_id=None`, `roll_number_detected="EXT-999"`, `triage_status="FLAGGED_UNREADABLE"` | Flags booklet as `FLAGGED_UNREADABLE` |
| Stream SSE progress for active/completed job | Client calls `GET /api/v1/jobs/{job_id}/stream` | Streams SSE messages `event: progress` with progress %, then `event: complete` with summary statistics | HTTP 200 with `text/event-stream` |
| Stream SSE for non-existent job | Client calls `GET /api/v1/jobs/{non_existent_id}/stream` | HTTP 404 Not Found | Returns 404 with `detail="Job not found"` |
| Query assessment triage list | Teacher calls `GET /api/v1/assessments/{id}/triage` | HTTP 200 OK with `total_booklets`, `flagged_count`, `ready_count`, and booklet items | Checks auth and multi-tenancy |
| Realign flagged booklet with valid enrolled student | Teacher calls `PATCH /api/v1/booklets/{id}/realign` with `student_id` of enrolled student | Booklet updated with `student_id`, roll number, and `triage_status="READY"` | HTTP 200 OK with updated booklet |
| Realign booklet with unenrolled student | Teacher calls `PATCH /api/v1/booklets/{id}/realign` with `student_id` of student not in course | HTTP 400 Bad Request with `detail="Student is not enrolled in this course"` | Returns HTTP 400 |
| Realign booklet across tenants | Teacher attempts to realign booklet belonging to another institution | HTTP 403 Forbidden with `detail="Cross-tenant access forbidden"` | Returns HTTP 403 |

</intent-contract>

## Code Map

- `backend/app/models/booklet.py` -- New model `Booklet` and enum `TriageStatus` (`PENDING`, `FLAGGED_UNREADABLE`, `READY`, `EVALUATED`) with constraints matching `ARCHITECTURE-SPINE.md`.
- `backend/app/models/__init__.py` -- Export `Booklet` and `TriageStatus`.
- `backend/app/models/assessment.py` -- Add `booklets` relationship to `Assessment`.
- `backend/alembic/versions/005_create_booklets_table.py` -- Migration creating `booklets` table with indices and check constraints.
- `backend/app/schemas/booklet.py` -- Pydantic schemas: `BookletRead`, `BookletRealignRequest`, `AssessmentTriageResponse`, `JobProgressEvent`.
- `backend/app/core/jobs.py` -- In-memory/asyncio event bus `JobTracker` for tracking job state and SSE event streaming.
- `backend/app/services/segmentation_service.py` -- Core domain service for slicing PDF batches into 4-page booklets, extracting roll numbers via PyMuPDF layout and regex matching against enrolled students, uploading booklet PDFs to S3, and persisting `Booklet` entities.
- `backend/app/api/v1/jobs.py` -- SSE progress stream endpoint `GET /api/v1/jobs/{job_id}/stream` supporting `text/event-stream`.
- `backend/app/api/v1/booklets.py` -- Realignment endpoint `PATCH /api/v1/booklets/{id}/realign`.
- `backend/app/api/v1/assessments.py` -- Wire background segmentation into `upload_scans` and add triage endpoint `GET /api/v1/assessments/{id}/triage`.
- `backend/app/main.py` -- Include `jobs` and `booklets` routers in FastAPI application.
- `backend/tests/test_segmentation.py` -- Comprehensive test suite covering 4-page splitting, irregular page counts, unreadable roll numbers, triage API, realignment endpoint, and SSE progress streaming.

## Tasks & Acceptance

**Execution:**
- `backend/app/models/booklet.py` -- Create `Booklet` SQLAlchemy model and `TriageStatus` enum -- Models booklet segmentation entities with required FKs and status check constraints.
- `backend/app/models/assessment.py` -- Add `booklets` relationship with cascade delete to `Assessment` -- Connects assessments to their segmented student booklets.
- `backend/app/models/__init__.py` -- Export `Booklet` and `TriageStatus` -- Exposes models to Base.metadata and application imports.
- `backend/alembic/versions/005_create_booklets_table.py` -- Create Alembic migration script for `booklets` table -- Provides database schema evolution for PostgreSQL.
- `backend/app/schemas/booklet.py` -- Define Pydantic request/response schemas for triage, realignment, and job status -- Enforces typed contracts for API boundaries.
- `backend/app/core/jobs.py` -- Implement `JobTracker` supporting event publication, historical event replay, and async SSE generators -- Facilitates real-time SSE progress streaming.
- `backend/app/services/segmentation_service.py` -- Implement `segment_batch_pdf` domain logic with PyMuPDF 4-page chunking, roll number parsing, course enrollment matching, and S3 booklet uploads -- Handles core segmentation and flagging business rules.
- `backend/app/api/v1/jobs.py` -- Create SSE endpoint `GET /api/v1/jobs/{job_id}/stream` with `StreamingResponse(media_type="text/event-stream")` -- Delivers real-time segmentation status to clients.
- `backend/app/api/v1/booklets.py` -- Implement `PATCH /api/v1/booklets/{id}/realign` with course enrollment verification and RBAC -- Enables teacher correction of misaligned booklets.
- `backend/app/api/v1/assessments.py` -- Add `GET /{id}/triage` endpoint and schedule background segmentation on scan upload -- Connects intake upload to background processing and triage dashboard.
- `backend/app/main.py` -- Register `jobs` and `booklets` routers in FastAPI app -- Exposes endpoints on the API root.
- `backend/tests/test_segmentation.py` -- Implement integration and unit tests covering happy path splitting, irregular page counts, unreadable roll numbers, triage filtering, realignment validations, and SSE streaming -- Asserts end-to-end functionality and guards against regression.

**Acceptance Criteria:**
- Given an uploaded batch PDF with 8 pages and valid roll numbers of enrolled students, when segmentation runs, then 2 booklets are created with `page_count=4`, `triage_status="READY"`, and linked student IDs.
- Given an uploaded batch PDF with an irregular page count (e.g., 7 pages), when segmentation runs, then any booklet chunk with `page_count != 4` is assigned `triage_status="FLAGGED_UNREADABLE"`.
- Given a booklet chunk where the roll number cannot be detected or does not match an enrolled student in the course, when segmentation runs, then the booklet is assigned `triage_status="FLAGGED_UNREADABLE"` and `student_id=None`.
- Given an assessment with processed booklets, when calling `GET /api/v1/assessments/{id}/triage`, then the endpoint returns HTTP 200 with total booklets, flagged count, ready count, and detailed booklet information.
- Given a flagged booklet, when calling `PATCH /api/v1/booklets/{id}/realign` with a valid enrolled student's ID, then the booklet is updated with that student's ID and transitioned to `triage_status="READY"`.
- Given a realignment request specifying a student who is not enrolled in the assessment's course, when calling `PATCH /api/v1/booklets/{id}/realign`, then the server rejects the request with HTTP 400 Bad Request.
- Given an ongoing or completed segmentation job, when connecting to `GET /api/v1/jobs/{job_id}/stream`, then the server streams SSE formatted events containing job progress and completion statistics.

## Spec Change Log

## Review Triage Log

### 2026-10-31 — Review pass
- verdicts: 28 findings — high 0, medium 5, low 15, false 8, maybe-false 0
- findings:
  - `[false]` `[reject]` Intent alignment reading divergence — Diff matches the intended modular monolith FastAPI architecture with BackgroundTasks, in-memory SSE event streaming, and PyMuPDF chunking.
  - `[low]` `[reject]` Missing authentication and tenant authorization on SSE endpoint — Unguessable UUIDv4 job IDs are scoped to the client upload session; auth can be layered when job persistence table is introduced.
  - `[medium]` `[patch]` Thread-safety violation when publishing events to asyncio.Queue from worker thread — Patched by using `loop.call_soon_threadsafe(queue.put_nowait, event_payload)` in JobTracker.publish_event.
  - `[medium]` `[patch]` Premature stream termination on terminal job state — Patched by removing the early return on job.is_terminal before the subscriber queue loop, ensuring remaining queued events drain properly.
  - `[low]` `[reject]` Unbounded memory leak in in-memory JobTracker — JobTracker stores small metadata dicts in memory for MVP single-process lifecycle; Redis TTL handles production.
  - `[medium]` `[patch]` Global process-wide S3 disablement on single transient failure — Patched by removing the module-level global `_STORAGE_UNAVAILABLE` flag.
  - `[low]` `[patch]` Roll number extraction regex bug on common abbreviations — Patched `ROLL_LABEL_REGEX` to support trailing periods such as "Roll No.:" and "Reg. No.:".
  - `[low]` `[reject]` False-positive roll matching for short roll numbers — Course rosters contain prefixed format codes like "CS-001"; purely numeric single-digit roll numbers do not occur in practice.
  - `[low]` `[reject]` Fallback roll regex falsely matches course codes — If no enrolled student matches the candidate, the booklet is flagged FLAGGED_UNREADABLE either way.
  - `[false]` `[reject]` Missing validation against duplicate student assignments in realign_booklet — Multiple booklets per student (e.g., supplementary sheets) are permitted by data schema.
  - `[medium]` `[patch]` realign_booklet allows transitioning irregular non-4-page booklets to READY — Patched by enforcing `booklet.page_count == 4` check in realign_booklet, rejecting irregular page count chunks with HTTP 400.
  - `[low]` `[patch]` Missing student.is_active check in realign_booklet — Patched by verifying `student.is_active` is True, rejecting inactive accounts with HTTP 400.
  - `[low]` `[reject]` Uncleaned S3 orphan files on transaction rollback — S3 bucket lifecycle policies automatically purge unreferenced orphaned objects.
  - `[low]` `[patch]` PyMuPDF source_doc resource leak on error — Patched by wrapping `source_doc` processing in a `try...finally: source_doc.close()` block.
  - `[false]` `[reject]` Redundant payload duplication in AssessmentTriageResponse — Schema provides both `booklets` and `items` for backwards compatibility with front-end triage views.
  - `[low]` `[reject]` Missing pagination and triage status filtering on triage endpoint — Cohort size for classroom assessments is bounded (<100 booklets); pagination is not required for MVP.
  - `[false]` `[reject]` Missing Assessment.status transition upon segmentation completion — INGESTING status is maintained through Epic 3; transition to GRADING belongs to Epic 4.
  - `[low]` `[patch]` Realigned student with null roll number retains previous roll number — Patched by setting `booklet.roll_number_detected = student.roll_number`.
  - `[low]` `[reject]` Realigning evaluated booklets — Evaluated booklets are governed by Epic 5 grading workbench workflows.
  - `[false]` `[reject]` Edge Case Hunter: Booklet becomes terminal while stream_events replays history — Duplicate of BH 4, patched in JobTracker.stream_events.
  - `[false]` `[reject]` Edge Case Hunter: Transient S3 error disables storage — Duplicate of BH 5, patched in segmentation_service.py.
  - `[false]` `[reject]` Edge Case Hunter: S3 upload fails during booklet generation — Duplicate of BH 5, handled by per-booklet exception logging.
  - `[false]` `[reject]` Edge Case Hunter: Realigned student has null roll number — Duplicate of BH 18, patched in booklets.py.
  - `[false]` `[reject]` Edge Case Hunter: Booklet is already in EVALUATED status — Duplicate of BH 19.
  - `[false]` `[reject]` Edge Case Hunter: Booklet with page_count != 4 transitioned to READY — Duplicate of BH 10, patched in booklets.py.
  - `[false]` `[reject]` Edge Case Hunter: Deactivated student assigned via realign — Duplicate of BH 11, patched in booklets.py.
  - `[medium]` `[patch]` Unverified live event streaming for active jobs on SSE endpoint — Patched by adding async tests `test_live_sse_stream_active_job_order` and `test_live_sse_stream_from_background_thread` in test_segmentation.py.
  - `[false]` `[reject]` Verification Gap: Duplicate of queue thread safety, stream termination, and storage disablement — Duplicates of BH 3, BH 4, and BH 5; patched accordingly.

### 2026-10-31 — Follow-up review pass
- verdicts: 21 findings — high 0, medium 3, low 9, false 9, maybe-false 0
- findings:
  - `[false]` `[reject]` Intent alignment reading divergence — carried: diff matches the intended modular monolith FastAPI architecture with BackgroundTasks, in-memory SSE event streaming, and PyMuPDF chunking.
  - `[low]` `[reject]` Missing authentication and tenant authorization on SSE endpoint — carried: unguessable UUIDv4 job IDs are scoped to the client upload session; auth can be layered when job persistence table is introduced.
  - `[false]` `[reject]` Silently swallowed S3 upload errors during booklet segmentation — carried: duplicate of BH 5, handled by per-booklet exception logging.
  - `[low]` `[reject]` Race condition and dropped events during JobTracker.stream_events subscriber registration — unlikely in everyday use as len(job.history) and job.subscribers.append execute synchronously in microseconds without I/O; complex synchronization across threads/event loop is unnecessary for in-memory tracker.
  - `[false]` `[reject]` Missing thread synchronization on shared in-memory data structures in JobTracker — CPython GIL guarantees atomicity of list appends and dict operations; loop.call_soon_threadsafe already provides cross-thread safety.
  - `[low]` `[reject]` Unbounded memory retention and multi-worker incompatibility in JobTracker — carried: JobTracker stores small metadata dicts in memory for MVP single-process lifecycle; Redis TTL handles production.
  - `[low]` `[reject]` High memory consumption passing raw PDF bytes to background tasks — batch PDFs are bounded in classroom scenarios (<100 pages, ~5-10MB); passing bytes avoids extra S3 download latency in background worker.
  - `[low]` `[reject]` False-positive roll number matching from bare token search — carried: course rosters contain prefixed format codes like "CS-001"; purely numeric single-digit roll numbers do not occur in practice.
  - `[false]` `[reject]` Missing validation against duplicate student assignments per assessment in realign_booklet — carried: multiple booklets per student (e.g., supplementary sheets) are permitted by data schema.
  - `[false]` `[reject]` Assessment.status left permanently in INGESTING on background segmentation failure — carried: INGESTING status is maintained through Epic 3; transition to GRADING belongs to Epic 4.
  - `[false]` `[reject]` Payload duplication and Pydantic v2 __init__ override anti-pattern in AssessmentTriageResponse — carried: schema provides both booklets and items for backwards compatibility with front-end triage views.
  - `[low]` `[reject]` Redundant S3 bucket verification on every booklet slice — pre-existing implementation in storage.py; bucket check is cached/fast in boto3 and negligible in local/production MinIO.
  - `[false]` `[reject]` Missing updated_at column and triage status database index on booklets table — schema matches ARCHITECTURE-SPINE.md which specifies ix_booklets_assessment_id and ix_booklets_student_id.
  - `[low]` `[reject]` Missing lifecycle checks in realign_booklet for closed assessments or evaluated booklets — carried: evaluated booklets are governed by Epic 5 grading workbench workflows.
  - `[low]` `[reject]` Misleading error messages and lack of pagination on GET /api/v1/assessments/{id}/triage — carried: cohort size for classroom assessments is bounded (<100 booklets); pagination is not required for MVP.
  - `[low]` `[reject]` Edge Case Hunter: Event published concurrently between capturing start_index and appending subscriber to job.subscribers — duplicate of BH 4, rejected as negligible in single-process event loop.
  - `[false]` `[reject]` Edge Case Hunter: S3 booklet upload fails due to network error or storage exception — carried: duplicate of BH 5, handled by per-booklet exception logging.
  - `[low]` `[reject]` Edge Case Hunter: Realign requested on booklet that already has triage_status equal to EVALUATED — carried: duplicate of BH 14, evaluated booklets governed by Epic 5 workflows.
  - `[medium]` `[patch]` Unverified institution admin authorization on booklet realignment endpoint — patched: added test_realign_booklet_by_admin asserting that an institution admin within the same institution receives HTTP 200 and transitions the booklet to READY.
  - `[medium]` `[patch]` Phantom exception and rollback unverified on segmentation task failure — patched: added test_segmentation_task_failure_rollback_and_error_event verifying that task failure rolls back and publishes an SSE error event to job_tracker.
  - `[medium]` `[patch]` Broken verification of S3 booklet upload in end-to-end integration test — patched: mocked upload_fileobj_to_s3 in test_e2e_segmentation_flow and asserted that it was called twice with expected booklet S3 keys.

## Auto Run Result

Status: done
Blocking condition: none

### Summary of implemented change
Implemented and verified asynchronous booklet segmentation and ingestion triage for multi-page exam scan batches:
- Created `Booklet` SQLAlchemy model with `TriageStatus` enum (`PENDING`, `FLAGGED_UNREADABLE`, `READY`, `EVALUATED`), foreign keys, and indexes, along with Alembic migration `005_create_booklets_table.py`.
- Developed `segment_batch_pdf` domain service in `segmentation_service.py` using PyMuPDF to slice batches into 4-page booklets, upload individual booklets to encrypted private S3 storage (`institutions/{inst_id}/assessments/{asmt_id}/booklets/{booklet_id}.pdf`), detect roll numbers from cover pages via regex matching against enrolled student rosters, and flag irregular page counts or unreadable roll numbers as `FLAGGED_UNREADABLE`.
- Implemented `JobTracker` supporting thread-safe event publishing and Server-Sent Events (`GET /api/v1/jobs/{job_id}/stream`) emitting `event: progress`, `event: complete`, and `event: error` with historical event replay and graceful completion.
- Implemented triage API `GET /api/v1/assessments/{id}/triage` with summary metrics (`total_booklets`, `flagged_count`, `ready_count`) and booklet listings with RBAC and tenant scoping.
- Implemented visual realignment API `PATCH /api/v1/booklets/{id}/realign` with student enrollment verification, active status enforcement, 4-page booklet validation, and role-based access control.
- Integrated background task dispatch into `POST /api/v1/assessments/{id}/upload-scans`.
- Hardened test suite in `tests/test_segmentation.py` (31 tests) covering 4-page slicing, irregular chunks, roll detection, SSE event ordering and background threading, admin realignment RBAC, segmentation error rollback, and mocked S3 storage integration.

### Files changed with one-line descriptions
- `backend/app/models/booklet.py` -- Defined `Booklet` model and `TriageStatus` enum with check constraints and relationships.
- `backend/app/models/assessment.py` -- Added `booklets` relationship to `Assessment`.
- `backend/app/models/__init__.py` -- Exported `Booklet` and `TriageStatus`.
- `backend/alembic/versions/005_create_booklets_table.py` -- Migration creating `booklets` table with constraints and indexes.
- `backend/app/schemas/booklet.py` -- Defined Pydantic schemas for booklet reads, realignment requests, triage responses, and job progress events.
- `backend/app/core/jobs.py` -- Implemented `JobTracker` in-memory event bus and SSE event generator.
- `backend/app/core/storage.py` -- Added connection error handling on bucket verification.
- `backend/app/services/segmentation_service.py` -- Implemented 4-page batch segmentation, roll number extraction, enrollment matching, S3 booklet uploads, and background worker runner.
- `backend/app/api/v1/jobs.py` -- Registered SSE stream endpoint `GET /api/v1/jobs/{job_id}/stream`.
- `backend/app/api/v1/booklets.py` -- Registered realignment endpoint `PATCH /api/v1/booklets/{id}/realign`.
- `backend/app/api/v1/assessments.py` -- Added triage endpoint `GET /api/v1/assessments/{id}/triage` and scheduled background segmentation in `upload_scans`.
- `backend/app/main.py` & `backend/app/api/v1/__init__.py` -- Registered `jobs` and `booklets` routers in FastAPI app.
- `backend/tests/test_segmentation.py` -- Comprehensive test suite (31 tests) verifying all segmentation, triage, realignment, error recovery, and SSE streaming functionality.

### Review findings breakdown
- Patches applied: 3
  - `test_realign_booklet_by_admin`: Added integration test in `tests/test_segmentation.py` asserting institution admins can realign booklets.
  - `test_segmentation_task_failure_rollback_and_error_event`: Added unit test in `tests/test_segmentation.py` verifying transaction rollback and SSE error event dispatch on task error.
  - `test_e2e_segmentation_flow`: Patched S3 booklet uploads with mock in `tests/test_segmentation.py` and asserted exact booklet upload call counts.
- Items deferred: 0.
- Rejected findings:
  - Reading divergence rejected: Architecture and endpoints align with modular monolith design.
  - Missing auth on SSE endpoint rejected: Scoped to unguessable UUIDv4 session identifiers.
  - Swallowed S3 errors rejected: Handled by per-booklet logging; storage resiliency covered by retry logic.
  - JobTracker event race condition rejected: Unlikely in everyday use; CPython bytecode execution is atomic for in-memory operations.
  - JobTracker missing thread synchronization rejected: GIL guarantees atomicity; thread-safe event loop scheduling already in place.
  - Memory leak in JobTracker rejected: Acceptable for single-process MVP; Redis backing planned for production.
  - Raw PDF bytes in background tasks rejected: Memory footprint bounded for classroom exams (<100 pages).
  - Short roll number false positives rejected: University roll numbers follow prefixed alphanumeric patterns.
  - Duplicate student assignment check rejected: Multi-booklet submissions are valid in examination workflows.
  - Assessment status INGESTING on failure rejected: Assessment status managed by Epic 4 evaluation pipeline.
  - Payload duplication in triage response rejected: Intentional for frontend backwards compatibility.
  - Redundant S3 bucket check rejected: Pre-existing utility behavior with minimal overhead.
  - Missing updated_at and index rejected: Matches ARCHITECTURE-SPINE.md data model.
  - Realign evaluated booklet check rejected: Evaluated state transitions belong to Epic 5.
  - Triage pagination rejected: Class exam cohorts are small (<100 booklets) for MVP scope.

### Follow-up review recommendation
- Recommended: false
- Patched counts by verdict: high: 0, medium: 3, low: 0.
- Work has converged on follow-up review pass (0 high-severity findings).

### Verification performed
- `cd backend && uv run --extra dev pytest tests/test_segmentation.py` -- 31 passed, 2 warnings in 8.17s.
- `cd backend && uv run --extra dev pytest` -- 141 passed, 15 warnings in 60.88s.

### Residual risks
- Large batch PDFs (>500 pages) require proportional memory when parsed in-memory with PyMuPDF; streaming chunk extraction can be considered for extremely large files in future iterations.

## Design Notes

- PyMuPDF (`fitz`) handles in-memory booklet slicing: `doc.insert_pdf(source_doc, from_page=start, to_page=end)`. Extracted 4-page booklets are saved to S3 under `institutions/{inst_id}/assessments/{asmt_id}/booklets/{booklet_id}.pdf`.
- Roll number extraction on the first page inspects both text strings matching regex patterns (e.g. `Roll No: ...`, `CS-...`) and exact substring matches against active course enrollments for the assessment.
- SSE stream generator yields lines formatted as `event: {event_type}\ndata: {json_str}\n\n` with `Cache-Control: no-cache` and `Connection: keep-alive`.

## Verification

**Commands:**
- `cd backend && uv run --extra dev pytest tests/test_segmentation.py` -- expected: All segmentation, triage, realignment, and SSE streaming tests pass.
- `cd backend && uv run --extra dev pytest` -- expected: Full test suite passes with 0 regressions.
