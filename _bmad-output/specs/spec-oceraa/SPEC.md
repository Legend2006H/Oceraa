---
id: SPEC-oceraa
companions:
  - ../../planning-artifacts/architecture/architecture-oceraa-2026-10-29/ARCHITECTURE-SPINE.md
  - ../../planning-artifacts/ux-designs/ux-oceraa-2026-10-29/DESIGN.md
  - ../../planning-artifacts/ux-designs/ux-oceraa-2026-10-29/EXPERIENCE.md
sources:
  - ../../planning-artifacts/prds/prd-oceraa-2026-10-29/prd.md
  - ../../implementation-artifacts/epics-and-stories.md
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability — consult them only if you need narrative rationale or prose color this contract intentionally omits.

# Oceraa — AI-Assisted Examination Evaluation Platform

## Why

Autonomous engineering and STEM colleges in India conduct continuous internal assessments generating thousands of physical, handwritten test papers each semester. Course instructors lose dozens of grading hours to repetitive rubric marking and arithmetic tallying errors, while academic departments face weeks of manual calculation to prepare mandatory National Board of Accreditation (NBA) and NAAC Course Outcome (CO/PO) attainment matrices. Oceraa provides an on-screen evaluation copilot that slashes grading turnaround by over 60%, eliminates arithmetic discrepancies through deterministic computation, links every provisional score to concrete student evidence, and automates accreditation analytics.

## Capabilities

- **CAP-1**
  - **intent:** Institution administrators, teachers, and students can authenticate securely and operate strictly within institutional tenant boundaries.
  - **success:** Authenticated sessions receive role-scoped JWT tokens, and requests targeting another institution's resources are rejected with HTTP 403.
- **CAP-2**
  - **intent:** Teachers can define courses, enroll students via CSV, and create assessments with structured, multi-criteria rubrics mapped to Course Outcomes.
  - **success:** Student rosters import with duplicate rejection, and rubrics enforce that criterion point allocations sum exactly to question totals.
- **CAP-3**
  - **intent:** Exam administrators can upload scanned multi-page answer sheet batches, split them into student booklets, and triage illegible submissions.
  - **success:** PDF batches upload to secure object storage, validate for minimum 150 DPI resolution, split into student booklets, and flag anomalies for manual triage.
- **CAP-4**
  - **intent:** The evaluation engine extracts individual question snippets, computes provisional marks against criteria, and links scores to verbatim evidence or spatial regions.
  - **success:** Evaluated questions receive criterion-level provisional marks citing student answer excerpts, while diagrams and low-confidence text are flagged for manual scoring.
- **CAP-5**
  - **intent:** Teachers can review student papers alongside rubric recommendations, adjust scores via keyboard navigation, and finalize batches with immutable audit logging.
  - **success:** Single-click overrides recalculate totals deterministically, all revisions record immutable audit entries, and batches finalize only when all papers are verified.
- **CAP-6**
  - **intent:** Students can access their evaluated papers and teacher-approved marks, and submit limited clarification requests within an established time window.
  - **success:** Students log in via secure email OTP, view only teacher-approved feedback, and submit up to 2 clarification inquiries within 5 days of publication.
- **CAP-7**
  - **intent:** Academic leaders and teachers can export NBA/NAAC attainment reports and inspect question difficulty and misconception analytics across cohorts.
  - **success:** System generates formatted Excel reports calculating Course Outcome attainment percentages matching institutional thresholds, and displays cohort misconception trends.

## Constraints

- Human-in-the-loop sovereignty: all AI-generated scores are provisional until authenticated teacher approval; no unapproved mark is ever published.
- Deterministic mark arithmetic in Python `decimal.Decimal`: zero reliance on LLM arithmetic for marks, totals, caps, or clamping.
- Evidence-linked scoring: every provisional mark must cite verbatim textual excerpts or spatial bounding box coordinates from the student's submission.
- Multi-tenant tenant isolation: every data model and query enforces strict `institution_id` partition.
- Cloud model privacy: enterprise Zero-Data-Retention (ZDR) configuration on model gateway calls; student PII stripped before dispatch.
- Scalable local containerization: local stack running PostgreSQL 16, Redis 7, MinIO, and FastAPI with complete offline testability.

## Non-goals

- Infallible handwriting recognition: unreadable scripts or hand-drawn diagrams are explicitly flagged for human scoring rather than guessed.
- Automated grade publishing without teacher sign-off: autonomous publishing is strictly barred.
- Full campus ERP / SIS replacement: student roster import is via CSV; bi-directional legacy ERP sync is deferred to post-MVP.
- On-premise air-gapped GPU inference during MVP: initial release targets cloud multimodal vision models (Gemini / GPT-4o / Claude) with ZDR.

## Success signal

- An instructor evaluates a 60-student batch of handwritten internal exam papers in under 90 minutes with zero arithmetic errors, and exports an audit-ready NBA Course Outcome attainment spreadsheet in a single click.

## Assumptions

- Assessment scans are supplied at or above 150 DPI via office automatic document feeder (ADF) scanners.
- Institutional students possess accessible college or personal email inboxes capable of receiving verification OTP passcodes.
