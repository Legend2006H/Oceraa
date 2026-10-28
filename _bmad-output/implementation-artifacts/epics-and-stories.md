---
title: 'Implementation Initiative: Oceraa — Epics and User Stories'
status: 'draft'
created: '2026-10-29'
updated: '2026-10-29'
project: 'oceraa'
altitude: 'epic'
author: 'Caravaggio (Visual Communication & Presentation Expert)'
---

# Implementation Initiative: Oceraa (AI-Assisted Exam Evaluation)

> **Execution Blueprint:** A dependency-ordered breakdown of the Oceraa MVP into bite-sized, testable user stories tailored for a single developer working with AI coding assistance.

```
┌────────────────────────────────────────────────────────────────────────┐
│                      EPIC DEPENDENCY PROGRESSION                       │
├────────────────────────────────────────────────────────────────────────┤
│ [Epic 1: Foundation & Auth] ──► [Epic 2: Courses & Rubrics]            │
│                                       │                                │
│                                       ▼                                │
│                             [Epic 3: Scan Ingestion]                   │
│                                       │                                │
│                                       ▼                                │
│                             [Epic 4: AI Evaluation Engine]             │
│                                       │                                │
│                                       ▼                                │
│                             [Epic 5: Teacher Workbench]                │
│                                       │                                │
│                   ┌───────────────────┴───────────────────┐            │
│                   ▼                                       ▼            │
│    [Epic 6: Student Results & Re-Eval]     [Epic 7: NBA Analytics]     │
│                   │                                       │            │
│                   └───────────────────┬───────────────────┘            │
│                                       ▼                                │
│                 [Epic 8: Deferred Integrations / Hardening]            │
└────────────────────────────────────────────────────────────────────────┘
```

---

## Epic 1: Foundation, Dev Environment & Authentication
*Goal: Establish the reproducible local containerized stack, database migrations, multi-tenant isolation, and JWT role-based access control.*

### Story 1.1: Docker Compose Local Environment & Database Migration Scaffold
* **User Outcome:** As a developer, I can boot the entire local backend, database, cache, and object storage with a single command so that I have a reproducible foundation for all downstream features.
* **Requirements & Constraints:**
  * Docker Compose running: PostgreSQL 16, Redis 7, MinIO (local S3), and a FastAPI health-check endpoint (`GET /api/v1/health`).
  * Alembic migration environment initialized with the base `institutions` table.
* **Dependencies:** None (Day 1 anchor).
* **Acceptance Criteria:**
  * Running `docker compose up` starts all 4 services without errors.
  * `curl http://localhost:8000/api/v1/health` returns `200 OK` with JSON `{"status": "healthy", "database": "connected", "storage": "connected"}`.
  * Running `alembic upgrade head` applies initial migration cleanly.
* **Automated Tests:** Pytest integration test `tests/test_health.py` asserting database connectivity and MinIO bucket creation.
* **Manual Verification:** Open browser at `http://localhost:9001` to view MinIO console and log into PostgreSQL via `psql`.
* **Security & Privacy:** No hardcoded production secrets; `.env.example` provided.
* **Definition of Done:** CI/CD passes; environment boots in <60 seconds on a fresh clone.

---

### Story 1.2: Multi-Tenant RBAC & JWT Authentication
* **User Outcome:** As an Institution Admin or Teacher, I can register and sign in securely to access my scoped institutional workspace.
* **Requirements & Constraints:**
  * Implement `users` table with password hashing (bcrypt / Argon2).
  * JWT access token generation (15-min TTL) with refresh tokens.
  * Enforce three roles: `INSTITUTION_ADMIN`, `TEACHER`, `STUDENT`.
  * FastAPI dependency `get_current_active_user` enforcing tenant `institution_id` isolation on all protected routes.
* **Dependencies:** Story 1.1.
* **Acceptance Criteria:**
  * `POST /api/v1/auth/login` returns JWT token containing `user_id`, `institution_id`, and `role`.
  * Requesting a protected route without token returns `401 Unauthorized`.
  * Teacher from Institution A cannot access resources belonging to Institution B (`403 Forbidden`).
* **Automated Tests:**
  * `tests/test_auth.py`: Token generation, invalid password rejection, expired token rejection.
  * `tests/test_tenant_isolation.py`: Cross-tenant request rejection.
* **Manual Verification:** Use Swagger UI (`/docs`) to log in as Teacher, obtain token, and verify protected endpoint.
* **Security & Privacy:** Passwords hashed with salt factor >= 12; tokens signed with HMAC-SHA256.
* **Definition of Done:** Auth service, DB migration, and test suite with 100% route-guard coverage.

---

## Epic 2: Course, Assessment & Rubric Management
*Goal: Allow teachers to create courses, import student rosters, and define multi-criteria exam rubrics with NBA Course Outcome (CO) tags.*

### Story 2.1: Course Creation & Student CSV Roster Ingestion
* **User Outcome:** As a Teacher, I can create a course (e.g., `CS201 — Data Structures`) and upload a student roster CSV so my class is populated for upcoming tests.
* **Requirements & Constraints:**
  * Endpoints: `POST /api/v1/courses`, `POST /api/v1/courses/{id}/students/import-csv`.
  * CSV format: `Roll_Number, Full_Name, Email`. Validate duplicate roll numbers within the course.
* **Dependencies:** Story 1.2.
* **Acceptance Criteria:**
  * Teacher uploads a 60-row CSV; all 60 students are enrolled in `enrollments` table.
  * Malformed CSV rows (missing email, duplicate roll number) return `422 Unprocessable Entity` with row-level error details.
* **Automated Tests:** `tests/test_roster_import.py` testing valid CSV, malformed CSV, and duplicate roll rejection.
* **Manual Verification:** Upload sample CSV via `/docs` and verify enrolled student count in database.
* **Security & Privacy:** Students are scoped strictly to the course's `institution_id`.
* **Definition of Done:** Course endpoints, CSV parser service, migration, and passing tests.

---

### Story 2.2: Assessment & Multi-Criteria Rubric Builder with Outcome Tags
* **User Outcome:** As a Teacher, I can create an assessment with questions, fractional sub-criteria marks, accepted alternative answers, and NBA CO tags.
* **Requirements & Constraints:**
  * Tables: `assessments`, `questions`, `rubric_criteria`.
  * Deterministic check: Sum of criterion marks must strictly equal `question.max_marks`.
  * Enforce Bloom's Taxonomy classification (`L1` to `L6`) and `co_tag` (e.g., `CO1` to `CO6`) per question.
* **Dependencies:** Story 2.1.
* **Acceptance Criteria:**
  * `POST /api/v1/assessments` creates an assessment with nested questions and criteria.
  * If a teacher creates a 5-mark question with criteria summing to 4.5 or 5.5, the API returns `400 Bad Request` with message: *"Criteria marks sum (4.5) does not match Question max marks (5.0)"*.
* **Automated Tests:** `tests/test_rubrics.py` testing valid rubric creation and arithmetic mismatch rejections.
* **Manual Verification:** Construct a 4-question mid-term assessment via API; verify correct relational records in Postgres.
* **Security & Privacy:** Only the assigned course instructor or institution admin can modify rubrics.
* **Definition of Done:** Assessment & rubric schema, validation service, API endpoints, and tests.

---

## Epic 3: Secure Answer-Sheet Ingestion & Validation
*Goal: Enable high-volume PDF batch uploading, page quality checks, and unreadable-page triage.*

### Story 3.1: Chunked Batch PDF S3 Upload with Pre-Flight Quality Check
* **User Outcome:** As a Teacher, I can upload a 240-page scanned PDF batch and immediately receive feedback on resolution, page count, and legibility.
* **Requirements & Constraints:**
  * Endpoint: `POST /api/v1/assessments/{id}/upload-scans`.
  * Chunked file upload directly to S3 with AES-256 encryption.
  * PDF pre-flight via `PyMuPDF`: verify resolution (>= 150 DPI), auto-rotate pages, and check total page count.
* **Dependencies:** Story 1.1, Story 2.2.
* **Acceptance Criteria:**
  * Uploading a 240-page PDF returns `202 Accepted` with a `job_id` in <3 seconds.
  * File is stored in S3 under private path: `institutions/{inst_id}/assessments/{asmt_id}/batches/{job_id}.pdf`.
  * Scans below 150 DPI or password-protected PDFs are rejected with clear error codes.
* **Automated Tests:** `tests/test_intake_preflight.py` testing valid PDF, low-DPI PDF, and encrypted PDF rejection.
* **Manual Verification:** Upload a sample 10-page test scan and inspect generated S3 object in MinIO browser.
* **Security & Privacy:** S3 bucket has public access blocked; files encrypted at rest.
* **Definition of Done:** S3 storage adapter, PDF pre-flight service, upload endpoint, and unit tests.

---

### Story 3.2: Asynchronous Booklet Segmentation & Ingestion Triage Screen
* **User Outcome:** As a Teacher, I can see uploaded PDFs automatically split into student booklets and manually fix any misaligned pages or missing roll numbers on a visual triage screen.
* **Requirements & Constraints:**
  * Celery/ARQ background task splits the batch PDF into 4-page student booklets (`booklets` table).
  * If page count is uneven or roll number is unreadable, status is set to `FLAGGED_UNREADABLE`.
  * Endpoint `GET /api/v1/assessments/{id}/triage` returns flagged booklets for quick visual realignment.
* **Dependencies:** Story 3.1.
* **Acceptance Criteria:**
  * A 240-page PDF is split into 60 `booklet` records in <30 seconds.
  * Teacher can re-assign or split misaligned pages via `PATCH /api/v1/booklets/{id}/realign`.
  * Frontend receives real-time progress updates via Server-Sent Events (`/api/v1/jobs/{job_id}/stream`).
* **Automated Tests:** `tests/test_segmentation.py` validating 4-page splitting and error handling for extra pages.
* **Manual Verification:** Upload a batch with 1 extra page; verify that triage endpoint flags the irregularity.
* **Security & Privacy:** Booklet records are linked to the tenant's enrolled student IDs.
* **Definition of Done:** Background splitter worker, SSE endpoint, triage API, and unit tests.

---

## Epic 4: AI Evaluation Engine with Evidence-Linked Provisional Scoring
*Goal: Implement question-chunked multimodal evaluation, strict deterministic mark validation, and diagram fallback flagging.*

### Story 4.1: Abstract Model Gateway Adapter & Rate-Limited Worker Queue
* **User Outcome:** As a developer, I can swap the underlying AI model (Gemini 1.5 Pro, GPT-4o, Claude 3.5 Sonnet) via configuration without touching evaluation logic.
* **Requirements & Constraints:**
  * Abstract base class `LLMProvider` with method `evaluate_question_chunk(prompt, image_crops)`.
  * Implement primary adapter using `LiteLLM` with enterprise Zero-Data-Retention (ZDR) configuration.
  * Worker queue throttled to max 50 requests per minute with exponential backoff on HTTP 429.
* **Dependencies:** Story 1.1, Story 3.2.
* **Acceptance Criteria:**
  * Switching `MODEL_PROVIDER=gemini/gemini-1.5-pro` to `gpt-4o` routes calls through the selected model.
  * Simulated HTTP 429 triggers exponential backoff (2s, 4s, 8s) up to 4 retries before failing.
* **Automated Tests:** `tests/test_model_gateway.py` with mock HTTP responses testing retries and provider switching.
* **Manual Verification:** Run a single-prompt test script with mock API keys and inspect structured output logs.
* **Security & Privacy:** Zero-Data-Retention enforced; API keys stored in environment variables, never committed.
* **Definition of Done:** Gateway class, rate-limited Celery worker, unit test suite with mock providers.

---

### Story 4.2: Question-Chunked Rubric Prompting with Bounding-Box Evidence
* **User Outcome:** As a Teacher, I receive structured provisional marks for each question where every mark is justified by an exact quote and bounding box from the student's answer.
* **Requirements & Constraints:**
  * Never send entire 30-page booklets in one prompt (`AD-2`).
  * Backend extracts the specific image snippet for Question N and dispatches a single-question evaluation prompt.
  * Model must return structured JSON: `{criterion_id, awarded_marks, evidence_quote, reasoning, confidence}`.
  * Store outputs in `provisional_judgments` table with `requires_manual_review` boolean.
* **Dependencies:** Story 4.1, Story 2.2.
* **Acceptance Criteria:**
  * AI evaluates Question 1 (5 marks, 3 criteria) and populates `provisional_judgments` with 3 separate criterion records.
  * Each record contains a verbatim substring from the student's answer text.
* **Automated Tests:** `tests/test_chunked_evaluator.py` asserting JSON structure, criterion mapping, and evidence presence.
* **Manual Verification:** Pass a sample handwritten answer image and rubric; verify output JSON in Postgres.
* **Security & Privacy:** Student roll numbers and names are stripped from the image crop before sending to model.
* **Definition of Done:** Chunking service, prompt template, JSON parser, DB persistence, and tests.

---

### Story 4.3: Deterministic Arithmetic Clamping & Diagram Fallback Flagging
* **User Outcome:** As an Institution, I am guaranteed that AI marks never exceed maximum limits and that hand-drawn diagrams are flagged for human review.
* **Requirements & Constraints:**
  * Deterministic Python validator enforces: `0 <= awarded_marks <= criterion.max_marks`.
  * If the model attempts to award 3.0 on a 2.5 criterion, the backend clamps it to 2.5 and logs a warning.
  * If a hand-drawn diagram is detected or OCR confidence < 70%, set `requires_manual_review = true` and `provisional_marks = NULL`.
* **Dependencies:** Story 4.2.
* **Acceptance Criteria:**
  * Test case with LLM returning marks > max is deterministically clamped to max.
  * Diagram test case flags `requires_manual_review = true` and leaves score unassigned for the teacher.
* **Automated Tests:** `tests/test_arithmetic_validator.py` with 20 edge-case scoring scenarios.
* **Manual Verification:** Trigger an evaluation on an answer with a circuit schematic; confirm caution flag in database.
* **Security & Privacy:** All arithmetic performed in Python `decimal.Decimal`, zero reliance on LLM calculations.
* **Definition of Done:** Validator engine, diagram detection heuristic, unit tests with 100% boundary coverage.

---

## Epic 5: Teacher Review, Approval & Audit History
*Goal: Build the split-screen evaluation workbench, keyboard-driven single-click overrides, and immutable change logging.*

### Story 5.1: Split-Screen Evaluation Workbench with Synchronized PDF Highlighting
* **User Outcome:** As a Teacher, I can see the student's scanned paper on the left and the interactive rubric copilot on the right, with automatic text highlighting.
* **Requirements & Constraints:**
  * React + Vite desktop view (55% PDF viewport / 45% Rubric card).
  * Clicking an AI evidence explanation scrolls and highlights the matching region on the PDF canvas.
  * Zoom, pan, and page flip response time < 100ms.
* **Dependencies:** Story 3.2, Story 4.2, UX DESIGN.md tokens.
* **Acceptance Criteria:**
  * Opening `/teacher/assessments/{id}/grade/{booklet_id}` renders scanned pages and rubric side-by-side.
  * Clicking Criterion 1 highlights the relevant bounding box in sky-blue (`{colors.highlight-match}`).
* **Automated Tests:** Vitest + React Testing Library component test asserting split-screen render and highlight event emission.
* **Manual Verification:** Open workbench in Chrome, test zoom to 200%, verify highlight coordinates.
* **Security & Privacy:** PDF accessed via 15-minute time-limited pre-signed S3 URL.
* **Definition of Done:** React component, PDF viewer integration, bounding box highlight engine, responsive layout.

---

### Story 5.2: Single-Click Overrides, Keyboard Shortcuts & Immutable Audit Logging
* **User Outcome:** As a Teacher, I can adjust marks with single-key shortcuts (`0–9`, `Space` to approve, `→` next booklet) and know every change is audited.
* **Requirements & Constraints:**
  * Keyboard navigation: `Space` approves, `Tab` navigates criteria, `0–9` inputs marks, `→` loads next student.
  * Overriding an AI score changes the badge from amber dashed (`badge-provisional`) to emerald solid (`badge-approved`).
  * Every score adjustment writes an immutable record to `mark_revision_audits`.
* **Dependencies:** Story 5.1.
* **Acceptance Criteria:**
  * Pressing `Spacebar` approves the booklet and updates DB status to `APPROVED`.
  * Typing `4` on a 5-mark question immediately recalculates question total and cover page sum deterministically.
  * Overriding a score from 3 to 4 creates an audit entry with `previous_score=3`, `new_score=4`, `user_id`.
* **Automated Tests:**
  * Frontend: Keyboard event listener tests in Vitest.
  * Backend: `tests/test_audit_logging.py` asserting audit row creation upon score modification.
* **Manual Verification:** Grade 5 test booklets using only the keyboard; verify audit rows in Postgres.
* **Security & Privacy:** Audit log table is append-only; update/delete operations on audit logs are strictly revoked.
* **Definition of Done:** Keyboard interaction hooks, audit recording service, API endpoint, and tests.

---

### Story 5.3: Batch Finalization & Provisional-to-Approved State Transition
* **User Outcome:** As a Teacher, I can review the class marks summary and approve all verified booklets in one click before publishing.
* **Requirements & Constraints:**
  * Endpoint: `POST /api/v1/assessments/{id}/finalize-batch`.
  * Block finalization if any booklet has unassigned scores or unresolved triage flags.
  * Transition assessment status from `GRADING` to `REVIEW_READY`.
* **Dependencies:** Story 5.2.
* **Acceptance Criteria:**
  * If 58 of 60 booklets are approved, clicking Finalize returns a modal: *"2 booklets have unreviewed diagram flags. Complete review before finalizing."*
  * When all 60 are approved, batch transitions cleanly to `REVIEW_READY`.
* **Automated Tests:** `tests/test_batch_finalize.py` validating blocking behavior and state transition.
* **Manual Verification:** Attempt to finalize batch with 1 unreviewed paper; verify blocking modal in UI.
* **Security & Privacy:** Only the assigned instructor can finalize the assessment.
* **Definition of Done:** Batch finalization endpoint, validation logic, UI confirmation modal, and tests.

---

## Epic 6: Student Results, Feedback & Clarification Workflow
*Goal: Provide secure, passwordless student result viewing and a structured 5-day mark clarification inquiry channel.*

### Story 6.1: Student Secure Result Access via College Email OTP Magic-Link
* **User Outcome:** As a Student, I can sign in quickly using a one-time passcode sent to my college email without managing permanent passwords.
* **Requirements & Constraints:**
  * Endpoints: `POST /api/v1/auth/student/request-otp`, `POST /api/v1/auth/student/verify-otp`.
  * 6-digit cryptographic OTP (10-minute expiry, rate-limited to 3 attempts).
  * Scoped token granting read-only access to the student's own enrolled assessments.
* **Dependencies:** Story 1.2, Story 5.3.
* **Acceptance Criteria:**
  * Student enters valid enrolled email; receives 6-digit OTP.
  * Correct OTP returns a scoped student JWT; incorrect OTP after 3 attempts locks the session for 15 minutes.
* **Automated Tests:** `tests/test_student_otp.py` testing OTP generation, validation, expiration, and rate-limiting.
* **Manual Verification:** Request OTP via Swagger/UI, verify arrival in console/email, log in successfully.
* **Security & Privacy:** Enforces DPDP Act data minimization; students cannot see peer records.
* **Definition of Done:** OTP generator service, email delivery stub, verification endpoint, and tests.

---

### Story 6.2: Question-Wise Marksheet & Evidence Viewer (Mobile-First)
* **User Outcome:** As a Student, I can view my marked answer paper on my mobile phone with question-wise scores and teacher remarks.
* **Requirements & Constraints:**
  * Mobile-responsive view (`S-2`) rendering scanned pages with teacher's approved digital marks and comments.
  * Provisional AI notes are completely scrubbed; only teacher-approved feedback is visible.
* **Dependencies:** Story 6.1.
* **Acceptance Criteria:**
  * Mobile viewport (375px) renders clean scrollable question cards with score fractions (e.g., `8.5 / 10.0`).
  * Expanding Question 1 displays teacher remark: *"Correct derivation, minor sign error in step 2"*.
* **Automated Tests:** Vitest component test asserting mobile layout rendering and absence of provisional AI tags.
* **Manual Verification:** Open marksheet on mobile device / responsive emulator; verify legibility and zoom.
* **Security & Privacy:** Pre-signed S3 PDF URLs scoped strictly to the authenticated student's booklet.
* **Definition of Done:** Mobile React component, backend sanitized result endpoint, and frontend tests.

---

### Story 6.3: 5-Day Clarification Inquiry Submission & Teacher Inbox
* **User Outcome:** As a Student, I can submit a 300-character clarification inquiry on up to 2 questions, and my teacher can resolve it with an updated mark.
* **Requirements & Constraints:**
  * Table: `reevaluation_inquiries`.
  * Student can raise inquiries only within 5 calendar days of result publication (`FR-16`). Max 2 questions per student.
  * Teacher has dedicated inbox (`T-8`) to accept (updating mark) or dismiss (with note).
* **Dependencies:** Story 6.2, Story 5.2.
* **Acceptance Criteria:**
  * Student submits note: *"Formula written at bottom of Page 2"*; inquiry appears in teacher inbox.
  * After 5 days from publication, the inquiry submission button is disabled.
  * Teacher accepts inquiry; score updates from 4 to 5, and student marksheet updates immediately.
* **Automated Tests:** `tests/test_inquiries.py` validating submission, 5-day expiration check, and mark adjustment.
* **Manual Verification:** Submit inquiry from student view, switch to teacher view, adjust mark, verify updated total.
* **Security & Privacy:** Anti-spam limit strictly enforced (max 2 questions per student per assessment).
* **Definition of Done:** Inquiry endpoints, teacher resolution UI, audit log linkage, and tests.

---

## Epic 7: Classroom Analytics & NBA Outcome Attainment
*Goal: Automate mandatory NBA/NAAC Course Outcome attainment spreadsheets and highlight cohort misconceptions.*

### Story 7.1: Automated NBA/NAAC Course Outcome (CO) Excel Export Engine
* **User Outcome:** As a Teacher or HOD, I can download an audit-ready NBA Course Outcome Attainment spreadsheet with one click.
* **Requirements & Constraints:**
  * Endpoint: `GET /api/v1/assessments/{id}/export-nba`.
  * Uses `openpyxl` to generate formatted `.xlsx` file mapping Question scores to `CO1`–`CO6` against institutional threshold (e.g., >= 60% = attained).
* **Dependencies:** Story 5.3, Story 2.2.
* **Acceptance Criteria:**
  * Clicking Export downloads `CS201_MidTerm1_NBA_Attainment.xlsx`.
  * Spreadsheet contains: Student Mark Roster, Question-to-CO Mapping, Class Attainment Percentage per CO.
  * Generated formulas calculate column averages matching manual calculation with 100% precision.
* **Automated Tests:** `tests/test_nba_export.py` validating generated Excel cell values, formulas, and headers.
* **Manual Verification:** Open exported `.xlsx` in Microsoft Excel; verify layout and formula validity.
* **Security & Privacy:** Only authorized course instructors and department admins can export class attainment data.
* **Definition of Done:** Excel generation service, export API endpoint, and automated test suite.

---

### Story 7.2: Question Difficulty & Cohort Misconception Analytics Dashboard
* **User Outcome:** As a Teacher, I can see which questions had the highest deduction rates and common student misconceptions across the class.
* **Requirements & Constraints:**
  * Endpoint: `GET /api/v1/assessments/{id}/analytics`.
  * Computes: Question average, difficulty index, and clusters deduction reasons from criterion evaluations.
* **Dependencies:** Story 7.1.
* **Acceptance Criteria:**
  * Analytics dashboard displays bar chart of question scores and alert: *"42% of students lost marks on Question 3 (Boundary Condition)"*.
* **Automated Tests:** `tests/test_analytics.py` testing statistical averages and clustering logic.
* **Manual Verification:** View analytics screen for a graded 60-student batch; confirm visual chart rendering.
* **Security & Privacy:** Aggregated cohort metrics contain no individual student PII.
* **Definition of Done:** Analytics aggregation service, dashboard UI component, and tests.

---

## Epic 8: Deferred Classroom Integrations & Production Hardening
*Goal: Institutional integrations and production scalability deferred to post-MVP phase.*

* **Story 8.1 (Deferred):** Campus ERP Roster Sync (CollPoll / MasterSoft / Contineo API integration).
* **Story 8.2 (Deferred):** On-Premise Air-Gapped Model Inference (Local Qwen2-VL deployment on campus GPU).
* **Story 8.3 (Deferred):** Mobile Camera Scanning Companion App for Departmental Lab Technicians.
* **Story 8.4 (Deferred):** Automated Student Email Report Delivery with PDF attachment.

---

## Architecture Decisions Requiring Confirmation Before Execution

1. **Background Worker Engine:** Endorsed **ARQ + Redis** (lightweight async Python sharing FastAPI's event loop) over Celery for leaner single-developer maintenance.
2. **Local Development OCR:** Endorsed starting with **Direct Multimodal Cloud Vision (Gemini 1.5 Pro / GPT-4o)** for the pilot rather than self-hosting heavy OCR engines (PaddleOCR), to keep your local machine lightweight.
3. **Student Authentication:** Endorsed **Email OTP Magic-Links** for the pilot to eliminate password management overhead for 120 students.
