# Epic 6 Context: Student Results, Feedback & Clarification Workflow

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Provide secure, passwordless student result viewing, mobile-responsive question-wise marksheet with scrubbed AI tags, and a structured 5-day mark clarification inquiry channel.

## Stories

- Story 6.1: Student Secure Result Access via College Email OTP Magic-Link
- Story 6.2: Question-Wise Marksheet & Evidence Viewer (Mobile-First)
- Story 6.3: 5-Day Clarification Inquiry Submission & Teacher Inbox

## Requirements & Constraints

- Student Secure Authentication:
  - Endpoints: `POST /api/v1/auth/student/request-otp`, `POST /api/v1/auth/student/verify-otp`.
  - 6-digit cryptographic OTP (10-minute expiry, rate-limited to 3 attempts, 15-minute lockout on failure).
  - Scoped student JWT token granting read-only access strictly to the student's own enrolled assessments and booklets.
  - DPDP Act compliance: data minimization, strict isolation from peer records.
- Question-Wise Marksheet & Evidence Viewer (Mobile-First):
  - Mobile-responsive view (`S-2`, 375px+) rendering scanned pages with teacher's approved digital marks and comments.
  - Strict data isolation: provisional AI notes/tags are completely scrubbed; only approved marks are visible (`AD-3`).
  - Pre-signed S3 PDF URLs scoped strictly to authenticated student's booklet (15-minute expiry).
  - Clean question cards displaying score fractions (e.g. `8.5 / 10.0`) and teacher remarks.
- 5-Day Clarification Inquiry Submission & Teacher Inbox:
  - Database table: `reevaluation_inquiries` (`id`, `approved_mark_id`, `student_id`, `student_note`, `status`, `teacher_response`, `resolved_at`, `created_at`).
  - Students can raise inquiries only within 5 calendar days of result publication (`FR-16`).
  - Anti-spam constraint: max 2 questions per student per assessment. Max 300 characters per note.
  - Dedicated teacher inbox (`T-8`, `/teacher/assessments/:id/inquiries`) to accept (updating score and creating audit log) or dismiss (with note).
- Automated tests:
  - Backend: `tests/test_student_otp.py` (OTP generation, validation, expiration, rate limiting) and `tests/test_inquiries.py` (submission, 5-day expiration check, mark adjustment).
  - Frontend: Vitest component tests asserting mobile layout rendering, question cards, and absence of provisional AI tags.

## Technical Decisions

- Modular Monolith (FastAPI + SQLAlchemy + Alembic).
- Mobile-first React UI + Tailwind CSS.
- Email OTP delivery service stub with mock logging for local testing.
- Strict data isolation: students only read `approved_marks` and `booklet` files, never `provisional_judgments`.

## Cross-Story Dependencies

- Epic 6 depends on Epic 1 (Auth Foundation), Epic 5 (Approved Marks & Batch Finalization).
- Story 6.2 depends on Story 6.1.
- Story 6.3 depends on Story 6.2 and Story 5.2 (Mark Revision Audits).
