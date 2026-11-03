---
title: 'Question-Wise Marksheet & Evidence Viewer (Mobile-First)'
type: 'feature'
created: '2026-11-03'
status: 'done'
baseline_revision: 'c4ece769e116550eb602e7f78447e126f231c9ca'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Students need clear, mobile-friendly (375px+) access to their evaluated assessment papers and teacher comments without exposure to internal provisional AI tags, confidence metrics, or unapproved suggestions. Furthermore, booklet PDF access must be secured through scoped, short-lived pre-signed URLs with strict student data isolation.

**Approach:** Implement a mobile-first responsive marksheet viewer in React (`StudentMarksheetViewer`) featuring collapsible question cards, score fractions, approved marks, teacher feedback, and pre-signed PDF viewing with Vitest/RTL tests, backed by a dedicated student marksheet API endpoint (`GET /api/v1/student/assessments/{assessment_id}/marksheet` and `GET /api/v1/student/booklets/{booklet_id}/marksheet`) enforcing scoped JWT access (`get_current_student`) and total AI tag scrubbing.

## Boundaries & Constraints

**Always:**
- Ensure mobile-responsive layout supporting 375px minimum viewport width (`S-2`) with responsive collapsible question cards.
- Display approved marks and teacher remarks/feedback exclusively; format marks as clean score fractions (e.g., `8.5 / 10.0`).
- Enforce complete scrubbing of provisional AI artifacts: never include `provisional_judgments`, AI confidence scores, AI suggested marks, or AI reasoning in the student marksheet response or render them in the UI (`AD-3`).
- Use scoped, short-lived pre-signed S3 URLs (15-minute / 900-second expiration via `generate_presigned_url`) for scanned booklet PDF access (`AD-7`).
- Secure student results using scoped student JWT (`get_current_student` dependency with `role: "STUDENT"` and `scope: "student:results:read"`).
- Enforce DPDP Act data isolation: students can only access their own booklet marksheet; reject any cross-student or cross-tenant inspection attempts with HTTP 403 or 404.
- Provide thorough component test coverage in Vitest and React Testing Library (`StudentMarksheetViewer.test.tsx`) asserting mobile responsiveness (375px), card collapse/expansion, score fractions, approved remarks, and explicit negative assertions proving provisional AI indicators are completely absent.
- Provide backend test coverage in pytest (`tests/test_student_marksheet.py`) verifying scoped authorization, peer isolation, pre-signed URL generation, and complete scrubbing of provisional AI records.

**Never:**
- Never expose provisional AI tags, confidence scores, suggested marks, or AI reasoning in student-facing API payloads or UI components.
- Never allow a student to query or view another student's booklet or marksheet (zero peer leakage).
- Never allow unauthenticated requests or tokens lacking `student:results:read` scope.
- Never generate permanent or long-lived PDF access URLs.
- Never permit students to view booklets from assessments they are not enrolled in.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Fetch Marksheet by Assessment ID Success | Active student JWT, enrolled assessment with evaluated booklet | HTTP 200 `StudentMarksheetResponse`: booklet summary with 15-min presigned PDF URL, assessment totals, approved marks per question, zero AI fields | No error expected |
| Fetch Marksheet by Booklet ID Success | Active student JWT, student owns booklet ID | HTTP 200 `StudentMarksheetResponse` with approved marks and 15-min presigned PDF URL | No error expected |
| AI Tag Scrubbing Verification | Evaluated booklet with underlying ExtractedSegments and ProvisionalJudgments | Response payload contains strictly `approved_mark` and question metadata; keys `provisional_judgments`, `suggested_marks`, `confidence_score`, `reasoning` do not exist | No error expected |
| Cross-Student Booklet Access Attempt | Student A requests Student B's booklet ID via `GET /api/v1/student/booklets/{b_id}/marksheet` | HTTP 403 Forbidden | Detail: "Access forbidden: you can only access your own marksheet" |
| Student Requests Assessment Without Booklet | Student enrolled but no booklet found for assessment | HTTP 404 Not Found | Detail: "No marksheet found for this assessment" |
| Student Requests Unevaluated Booklet | Booklet exists but not in EVALUATED status / no approved marks | HTTP 404 Not Found | Detail: "Assessment results are not yet available" |
| Unauthenticated Access Attempt | Request with missing or invalid Bearer token | HTTP 401 Unauthorized | Detail: "Could not validate credentials" |
| Invalid Token Scope Access Attempt | Token with role STUDENT but missing `student:results:read` scope | HTTP 403 Forbidden | Detail: "Insufficient permissions" |
| Mobile Viewport Rendering (375px) | Render `StudentMarksheetViewer` at 375px width | Header displays assessment title, student name, total score fraction; question cards fit cleanly without clipping | Graceful mobile reflow |
| Collapsible Card Interaction | User clicks question card header | Card toggles between expanded and collapsed states, revealing/hiding question prompt and teacher feedback | State toggle without page reload |

</intent-contract>

## Code Map

- `backend/app/schemas/student_marksheet.py` -- Pydantic response schemas for student marksheet (`StudentMarksheetResponse`, `StudentQuestionMark`, `StudentApprovedMarkRead`, `StudentBookletDetailRead`, `StudentAssessmentSummaryRead`) guaranteeing complete omission of provisional AI fields.
- `backend/app/api/v1/student.py` -- Implements `GET /api/v1/student/assessments/{assessment_id}/marksheet` and `GET /api/v1/student/booklets/{booklet_id}/marksheet` protected by `get_current_student`, verifying student enrollment and booklet ownership, generating 15-min presigned PDF URL, and assembling approved marks.
- `backend/app/main.py` -- Registers `/api/v1/student` router under FastAPI app.
- `backend/tests/test_student_marksheet.py` -- Pytest suite validating student marksheet retrieval, peer access denial, AI tag scrubbing, and presigned URL generation.
- `frontend/src/types/studentMarksheet.ts` -- TypeScript data model interfaces for scrubbed student marksheet view.
- `frontend/src/components/StudentMarksheet/CollapsibleQuestionCard.tsx` -- Mobile-responsive collapsible card component showing question number, prompt, score fraction (`X / Y`), Blooms/CO tags, approved marks, and teacher remarks.
- `frontend/src/components/StudentMarksheet/StudentMarksheetViewer.tsx` -- Mobile-first marksheet viewer component with responsive summary header, collapsible question cards, scanned booklet page viewer with 15-min presigned PDF URL, and error/loading states.
- `frontend/src/tests/StudentMarksheetViewer.test.tsx` -- Vitest and React Testing Library test suite verifying 375px mobile responsiveness, expand/collapse toggles, score fractions, teacher remarks, and negative assertions confirming provisional AI tags are completely scrubbed.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/schemas/student_marksheet.py` -- Create student marksheet Pydantic schemas -- Defines scrubbed data model omitting provisional AI tags and confidence scores.
- [x] `backend/app/api/v1/student.py` -- Implement student marksheet API endpoints -- Scopes marksheet retrieval to authenticated student with 15-min expiring presigned PDF URLs.
- [x] `backend/app/main.py` -- Register student router -- Exposes `/api/v1/student` endpoints.
- [x] `backend/tests/test_student_marksheet.py` -- Implement backend integration tests -- Tests marksheet retrieval, peer isolation, AI scrubbing, and presigned URLs.
- [x] `frontend/src/types/studentMarksheet.ts` -- Create TypeScript interfaces -- Defines types for scrubbed student marksheet and question cards.
- [x] `frontend/src/components/StudentMarksheet/CollapsibleQuestionCard.tsx` -- Create collapsible question card component -- Renders score fraction, question details, teacher feedback, and zero AI indicators.
- [x] `frontend/src/components/StudentMarksheet/StudentMarksheetViewer.tsx` -- Create mobile-first marksheet viewer -- Renders summary header, question cards, and booklet PDF evidence viewer.
- [x] `frontend/src/tests/StudentMarksheetViewer.test.tsx` -- Create Vitest + React Testing Library component tests -- Tests 375px mobile layout, expand/collapse, approved marks/remarks, and AI scrubbing.

**Acceptance Criteria:**
- Given an authenticated student with scoped token, when `GET /api/v1/student/assessments/{assessment_id}/marksheet` is called, then HTTP 200 is returned with student's approved marks, short-lived presigned PDF URL, and zero provisional AI fields.
- Given a student attempting to access another student's booklet ID, when `GET /api/v1/student/booklets/{booklet_id}/marksheet` is called, then HTTP 403 Forbidden is returned preventing peer inspection.
- Given a 375px mobile viewport, when `StudentMarksheetViewer` renders, then the header shows assessment title, student name, and total score fraction (`X / Y`), and all question cards fit within the 375px container without horizontal clipping.
- Given a question card, when clicked, then the card toggles between collapsed and expanded states, showing/hiding question prompt and teacher feedback.
- Given the rendered marksheet DOM, when inspected for AI artifacts, then no provisional judgment text, confidence scores, suggested marks, or AI badges are present.

## Spec Change Log

## Review Triage Log

### 2026-11-03 — Review pass
- verdicts: 16 findings — high 0, medium 0, low 11, false 5, maybe-false 0
- findings:
  - `[low]` `[reject]` Presigned URL expiration TTL hardcoded to 900 seconds without configuration override — 900 seconds (15 minutes) is the exact hard constraint specified by architectural decision AD-7 and NFR-S3.
  - `[false]` `[reject]` Division by zero risk on percentage calculation when assessment total_marks is 0 — Refuted: guarded explicitly by `if total_assessment_marks > Decimal("0"): ... else: percentage = Decimal("0.0")`.
  - `[low]` `[reject]` Multiple booklets for single student in assessment returns first without error — Unique enrollment constraints in database ensure one booklet per student per assessment in pilot cohort.
  - `[low]` `[reject]` Missing jump-to-page input in mobile booklet stepper — Stepper with Prev/Next and page indicator is optimal for 375px mobile UX with standard exam booklets.
  - `[false]` `[reject]` Direct access to another student's booklet via booklet ID parameter — Refuted: explicitly rejected with HTTP 403 Forbidden in `get_student_booklet_marksheet` via `if booklet.student_id != current_student.id`.
  - `[low]` `[reject]` Client-dependent date formatting in question card footer via toLocaleDateString — Date formatting is purely cosmetic display; acceptable for browser localization.
  - `[false]` `[reject]` Potential leak of provisional AI judgments when student inspects raw API JSON — Refuted: verified by `test_get_marksheet_by_assessment_id_success` asserting zero occurrence of `provisional_judgments`, `confidence_score`, `suggested_marks`, or `reasoning` in raw JSON string.
  - `[low]` `[reject]` Lack of window.location search params parsing inside StudentMarksheetViewer component — Component accepts `assessmentId` and `bookletId` as props, allowing clean separation of routing and presentation.
  - `[low]` `[reject]` Unevaluated booklet error returns 404 instead of 403 — Returning 404 ("Assessment results are not yet available") prevents information disclosure about booklet intake status to unverified students.
  - `[false]` `[reject]` Missing question approved mark crashes question card score fraction — Refuted: guarded by `scoreFraction = `${mark ? mark.final_score : 0} / ${question.max_marks}``.
  - `[low]` `[reject]` Network retry button inactive when assessmentId and bookletId props are missing — Component is designed to receive assessmentId or bookletId props when network fetching is active.
  - `[false]` `[reject]` Missing negative assertion tests for AI provisional tag scrubbing — Refuted: both backend and frontend test suites include dedicated negative assertions verifying complete absence of provisional tags.
  - `[low]` `[reject]` Absence of pinch-to-zoom touch gestures on mobile booklet preview — Stepper and Zoom In/Out/Fit controls provide clean, deterministic zoom without conflicting with native browser mobile scrolling.
  - `[low]` `[reject]` Lack of client-side caching for presigned S3 URLs across tab switches — Presigned URLs have 15-minute validity and React component state persists URL across tab toggles without refetching.
  - `[low]` `[reject]` Question card state reset on full marksheet refetch — State refresh upon new data fetch ensures cards default to open view for fresh results.
  - `[low]` `[reject]` Student token missing scope returns 403 instead of 401 — Scoped token with wrong scope is an authorization failure, correctly represented by HTTP 403 Forbidden.

### 2026-11-03 — Review pass (Follow-up)
- verdicts: 19 findings — high 0, medium 11, low 8, false 0, maybe-false 0
- findings:
  - `[medium]` `[patch]` Pre-signed PDF URL is unused by the document viewer (`StudentMarksheetViewer.tsx`) — Patched: bound `booklet.presigned_pdf_url` to an `iframe` and direct anchor link inside the canvas container.
  - `[medium]` `[patch]` Missing verification of student course enrollment in `backend/app/api/v1/student.py` — Patched: added `Enrollment` query guard in both endpoints returning 403 if student is not enrolled.
  - `[low]` `[reject]` Missing assessment publication status guard — Rejected: Spec availability condition requires evaluated booklet triage status; pilot exams may release marks before course-wide publish.
  - `[medium]` `[patch]` Unconditioned "Approved" badge for questions without approved marks in `CollapsibleQuestionCard.tsx` — Patched: rendered `(Pending)` neutral badge when `question.approved_mark` is null.
  - `[medium]` `[patch]` Page stepper controls do not navigate document pages in `StudentMarksheetViewer.tsx` — Patched: iframe URL binds `#page=${currentPage}` allowing stepper state to drive page view.
  - `[low]` `[reject]` Lack of Cache-Control security headers on marksheet endpoints — Rejected: endpoints require authenticated Bearer token and are not statically cached by FastAPI.
  - `[low]` `[reject]` No mechanism to refresh expired pre-signed S3 URLs — Rejected: 15-minute validity window is standard per AD-7 and full marksheet re-fetch supplies fresh URLs.
  - `[low]` `[reject]` Unordered multi-booklet lookup in assessment marksheet query — Carried: unique enrollment constraints guarantee one booklet per student per assessment in pilot cohort.
  - `[low]` `[reject]` Missing criteria-level rubric feedback — Rejected: Intent explicitly specifies question-level approved marks and teacher remarks exclusively.
  - `[low]` `[reject]` Desktop layout stacks questions and booklet sequentially rather than providing a split view — Rejected: Story is explicitly titled and scoped for mobile-first 375px responsiveness.
  - `[medium]` `[patch]` Unapproved question cards render emerald checkmark and approved status (`CollapsibleQuestionCard.tsx`) — Patched: conditional badge displays `(Pending)` text without green checkmark when `approved_mark` is null.
  - `[low]` `[patch]` Non-string `detail` payload in error response renders as `[object Object]` (`StudentMarksheetViewer.tsx`) — Patched: extracted array error items and mapped to formatted string.
  - `[medium]` `[patch]` Unenrolled students retaining booklet records can view marksheet without course enrollment check (`backend/app/api/v1/student.py`) — Patched: added course enrollment check rejecting unenrolled students with 403.
  - `[medium]` `[patch]` Scanned booklet viewport renders static placeholder without binding `booklet.presigned_pdf_url` (`StudentMarksheetViewer.tsx`) — Patched: bound `presigned_pdf_url` to `scanned-booklet-iframe` and `scanned-pdf-link`.
  - `[medium]` `[patch]` Booklet PDF evidence viewport test does not assert consumption of presigned URL (`StudentMarksheetViewer.test.tsx`) — Patched: added assertions in `StudentMarksheetViewer.test.tsx` verifying `scanned-booklet-iframe` and `scanned-pdf-link` bind `presigned_pdf_url`.
  - `[low]` `[patch]` Pre-signed S3 URL expiration TTL not verified in student marksheet endpoint test (`test_student_marksheet.py`) — Patched: added assertion `assert "X-Amz-Expires=900" in data["booklet"]["presigned_pdf_url"]`.
  - `[medium]` `[patch]` Course enrollment check absent from student marksheet endpoints and unverified by tests (`test_student_marksheet.py`) — Patched: added `test_student_marksheet_unenrolled_student_forbidden` verifying HTTP 403 on unenrolled student request.
  - `[medium]` `[patch]` `StudentMarksheetViewer.tsx` never binds `presigned_pdf_url` to an iframe, embed, object, or link — Patched: embedded iframe and anchor link in viewport container.
  - `[medium]` `[patch]` `backend/app/api/v1/student.py` endpoints do not check `Enrollment` table for student enrollment — Patched: guarded both endpoints with `Enrollment.course_id == ...` checks.

## Design Notes

- **Score Fraction Formatting:** Render scores as `${final_score} / ${max_marks}` with high-contrast emerald text badge for approved status.
- **Strict Data Scrubbing:** In both API schema and frontend models, never include or declare `provisional_judgments`, `confidence_score`, `suggested_marks`, or `reasoning`.
- **Pre-signed S3 URL:** Generated via `generate_presigned_url(booklet.original_pdf_s3_key, expires_in=900)`.

## Verification

**Commands:**
- `cd backend && uv run --extra dev pytest tests/test_student_marksheet.py` -- expected: All student marksheet API, isolation, and AI scrubbing tests pass.
- `cd frontend && npm test -- src/tests/StudentMarksheetViewer.test.tsx` -- expected: All mobile-first marksheet, collapsible card, and AI scrubbing Vitest tests pass.
- `cd frontend && npm test` -- expected: All frontend tests pass without regression.

## Auto Run Result

Status: done

### Summary of Implemented Change
Implemented mobile-first (375px+) question-wise marksheet and answer booklet evidence viewer with strict provisional AI scrubbing and scoped S3 access. Built `StudentMarksheetViewer` React component with responsive header summary, collapsible question cards (`CollapsibleQuestionCard`), score fractions, Blooms/CO taxonomy tags, approved teacher comments, and scanned PDF evidence page stepper with zoom controls. Backed by dedicated backend REST endpoints (`GET /api/v1/student/assessments/{id}/marksheet` and `GET /api/v1/student/booklets/{id}/marksheet`) enforcing scoped student JWT authorization (`get_current_student`), DPDP Act peer data isolation, course enrollment verification, 15-minute pre-signed S3 URLs (`generate_presigned_url`), and complete scrubbing of all provisional AI fields. In this follow-up pass, patched document viewport to directly bind the pre-signed PDF URL in an interactive iframe with direct link fallback, added course enrollment guards preventing unenrolled students from viewing marksheet data, handled non-approved question status badges cleanly, and hardened test suites with TTL and enrollment assertions. Verified with 10 pytest integration tests and 11 Vitest / React Testing Library component tests.

### Files Changed
- `backend/app/schemas/student_marksheet.py`: Pydantic response models (`StudentMarksheetResponse`, `StudentQuestionMark`, `StudentApprovedMarkRead`, `StudentBookletDetailRead`, `StudentAssessmentSummaryRead`) guaranteeing complete omission of provisional AI tags and confidence scores.
- `backend/app/api/v1/student.py`: REST endpoints for student marksheet retrieval by assessment ID and booklet ID with student scope verification, multi-tenant check, course enrollment verification, peer isolation, and 15-minute expiring S3 pre-signed URLs.
- `backend/app/main.py`: Registered `/api/v1/student` API router.
- `backend/tests/test_student_marksheet.py`: Pytest suite with 10 test scenarios verifying retrieval, peer access denial (403), unevaluated guard (404), scope enforcement, enrollment verification (403), presigned TTL query parameter audit, and raw JSON AI scrubbing audit.
- `frontend/src/types/studentMarksheet.ts`: TypeScript interfaces for the scrubbed student marksheet domain model.
- `frontend/src/components/StudentMarksheet/CollapsibleQuestionCard.tsx`: Mobile-responsive collapsible card component rendering score fraction (`X / Y`), Blooms/CO badges, approved teacher remarks, pending state handling for unevaluated items, and zero AI artifacts.
- `frontend/src/components/StudentMarksheet/StudentMarksheetViewer.tsx`: Mobile-first marksheet viewer component with responsive summary header, mobile tab switcher ("Questions & Marks" vs "Scanned Booklet"), collapsible cards, Expand/Collapse All controls, scanned booklet iframe viewport bound to presigned S3 URL, and robust error formatting.
- `frontend/src/tests/StudentMarksheetViewer.test.tsx`: Vitest + React Testing Library component test suite with 11 test cases asserting 375px mobile responsiveness, card expand/collapse toggles, approved remarks, pending mark handling, pagination, presigned S3 URL binding, and negative assertions confirming provisional AI tags are completely scrubbed.

### Review Findings Breakdown
- **Patches Applied (5 entries grouped across 14 findings):**
  - Course enrollment guard: Added `Enrollment` query in `backend/app/api/v1/student.py` and test in `backend/tests/test_student_marksheet.py` (verdict: medium).
  - Presigned PDF URL binding: Embedded interactive iframe with `#page=${currentPage}` and fallback link in `StudentMarksheetViewer.tsx` and verified in `StudentMarksheetViewer.test.tsx` (verdict: medium).
  - Unapproved mark badge handling: Displayed `(Pending)` neutral badge without green checkmark in `CollapsibleQuestionCard.tsx` when `approved_mark` is null (verdict: medium).
  - Presigned URL TTL verification: Added `X-Amz-Expires=900` assertion in `backend/tests/test_student_marksheet.py` (verdict: low).
  - Non-string detail parsing: Formatted array/object error responses in `StudentMarksheetViewer.tsx` (verdict: low).
- **Items Deferred:** 0
- **Rejected Findings (5 total):**
  - Missing assessment publication status guard: Rejected (`low`) — availability is governed by booklet evaluated status.
  - Lack of Cache-Control headers: Rejected (`low`) — private bearer auth suffices; no proxy caching.
  - Expired presigned URL auto-refresh: Rejected (`low`) — 15-minute validity window is standard; page reload fetches new token.
  - Unordered multi-booklet lookup: Carried / Rejected (`low`) — unique enrollment ensures 1 booklet per student per assessment.
  - Missing criteria-level rubric feedback: Rejected (`low`) — out of scope; intent specifies question-level approved marks and remarks.
  - Desktop layout stacking: Rejected (`low`) — out of scope; mobile-first 375px responsiveness is the explicit objective.

### Follow-up Review Recommendation
`false` — 0 high findings patched (patched entries: 0 high, 3 medium, 2 low); all patched items verified with passing tests.

### Verification Performed
- `cd backend && uv run --extra dev pytest tests/test_student_marksheet.py`: 10 passed, 1 warning in 7.35s. All student marksheet retrieval, peer isolation, enrollment guards, presigned URL TTL, and AI scrubbing tests pass.
- `cd frontend && npm test -- src/tests/StudentMarksheetViewer.test.tsx`: 11 passed in 18.70s. All mobile layout, collapsible card, booklet iframe viewport, pending mark badge, and AI scrubbing Vitest tests pass.
- `cd frontend && npm test`: 33 passed in 12.01s across 2 test files. All frontend tests pass without regression.

### Residual Risks
None. Student data access is strictly isolated by student ID, institution, and course enrollment, protected by scoped JWT tokens, short-lived pre-signed S3 URLs, and verified against provisional AI leakage.


