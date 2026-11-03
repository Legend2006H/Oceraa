---
id: SPEC-epic-6
companions:
  - ../../planning-artifacts/architecture/architecture-oceraa-2026-10-29/ARCHITECTURE-SPINE.md
  - ../../implementation-artifacts/epic-6-context.md
sources:
  - ../../planning-artifacts/prds/prd-oceraa-2026-10-29/prd.md
  - ../../implementation-artifacts/epics-and-stories.md
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability — consult them only if you need narrative rationale or prose color this contract intentionally omits.

# Epic 6: Student Results, Feedback & Clarification Workflow

## Why

Students need transparent, timely access to their evaluated exam papers and actionable feedback without the administrative friction of handling permanent passwords for pilot cohorts. Furthermore, establishing a structured, time-bounded inquiry mechanism allows students to seek clarifications on specific rubric marks, reducing contentious re-evaluation dispute cycles from weeks down to under 48 hours while preserving teacher authority and grading integrity.

## Capabilities

- **CAP-1**
  - **intent:** Students can securely sign in using a time-limited one-time passcode sent to their college email to access their personal assessment results without password management overhead.
  - **success:** `POST /api/v1/auth/student/request-otp` generates a secure 6-digit OTP (10-minute expiry) sent to registered student email. `POST /api/v1/auth/student/verify-otp` validates the OTP, locks after 3 failed attempts for 15 minutes, and issues a scoped JWT granting read-only access strictly to the student's own booklets and results.
- **CAP-2**
  - **intent:** Students can inspect their evaluated answer booklet on mobile devices with question-wise marks and approved teacher remarks, with all provisional AI artifacts scrubbed.
  - **success:** Mobile-responsive marksheet view (`S-2`, 375px+) displays collapsible question cards, score fractions, approved marks, teacher comments, and short-lived pre-signed PDF viewports. Provisional AI flags, internal confidence scores, and unapproved suggestions are completely scrubbed.
- **CAP-3**
  - **intent:** Students can submit targeted clarification inquiries within 5 calendar days of publication for up to 2 questions, and teachers can resolve inquiries via a dedicated inbox.
  - **success:** Students submit inquiries (up to 300 characters, max 2 questions per assessment) within 5 days of publication. Teachers review inquiries in queue (`T-8`) to accept (updating mark and audit logs) or dismiss with explanation; student marksheet and total update deterministically.

## Constraints

- Modular monolith architecture following `ARCHITECTURE-SPINE.md` with FastAPI, SQLAlchemy, Alembic, and React frontend.
- Security & Privacy: Data minimization per DPDP Act; students can never view peer records or unapproved provisional AI marks (`AD-3`).
- Anti-spam guard: Strictly max 2 question inquiries per student per assessment, within 5 calendar days of result publication (`FR-16`).
- Storage security: Scanned answer sheets are accessed strictly via expiring pre-signed S3 URLs.
- Schema: Inquiries persist in `reevaluation_inquiries` table linked to `approved_marks`.

## Non-goals

- General student portal user management or permanent password reset workflows (handled via email OTP magic-link for pilot).
- Automated NBA/NAAC Course Outcome attainment export (scoped to Epic 7).
- Multi-evaluator blind reconciliation (scoped to Epic 8).

## Success signal

- A student receives an email OTP, signs in on mobile within 30 seconds, reviews question-by-question marks and teacher remarks with zero visible AI provisional metadata, and can submit an inquiry that resolves cleanly in the teacher's inbox with real-time mark updates.
