---
title: 'Product Requirements Document: Oceraa — AI-Assisted Examination Evaluation Platform'
status: 'draft'
created: '2026-10-29'
updated: '2026-10-29'
author: 'BMad Product Analyst'
project: 'oceraa'
target_segment: 'Autonomous Engineering & STEM Colleges in India'
---

# PRD: Oceraa (AI-Assisted Examination Evaluation Platform)

---

## 0. Document Purpose

This Product Requirements Document (PRD) defines the functional requirements, non-functional requirements, data governance guardrails, and user journeys for the Minimum Viable Product (MVP) of **Oceraa**. It is written for product engineers, system architects, and academic pilot stakeholders. It directly builds on the research findings in [`research.md`](file:///C:/Users/hrush/OneDrive/Desktop/oceeeee/_bmad-output/planning-artifacts/research/market-ai-assisted-handwritten-exam-evaluation-2026-10-29/research.md) and the approved [`brief.md`](file:///C:/Users/hrush/OneDrive/Desktop/oceeeee/_bmad-output/planning-artifacts/briefs/brief-oceraa-2026-10-29/brief.md).

---

## 1. Vision & Core Philosophy

Oceraa is an **On-Screen Evaluation Copilot for Continuous Internal Assessments** designed for autonomous engineering institutions in India. It assists course instructors in evaluating physical, handwritten internal test papers, eliminating arithmetic mark-tallying errors, reducing repetitive grading time by >60%, and automatically calculating mandatory **NBA/NAAC Course Outcome (CO/PO) attainment matrices**.

### Foundational System Axioms
1. **Human-in-the-Loop Sovereignity:** The AI is strictly an *advisor*. All AI-generated scores are marked as **Provisional**. No score is finalized or published without explicit, authenticated teacher approval.
2. **Deterministic Mark Integrity:** Mark calculations, caps, step-totals, and penalty rules are calculated with deterministic arithmetic algorithms, never by LLM math.
3. **Evidence-Linked Scoring:** Every provisional mark must cite verbatim textual excerpts or spatial bounding-box coordinates from the student's submission. Unbacked scores are rejected by the system.
4. **No Universal Accuracy Claims:** Oceraa does not claim infallible handwriting recognition or bias elimination; it flags low-confidence handwriting and unverified diagrams for human scrutiny.

---

## 2. Target Users & Jobs-to-be-Done (JTBD)

### 2.1 Jobs-to-be-Done
* **Course Instructor (Teacher):** *"When I receive 120 mid-term theory papers, I want to review AI-suggested marks against a consistent rubric side-by-side on my screen, so that I finish grading in hours without arithmetic mistakes or losing my weekend."*
* **Head of Department (HOD) / Dean of Academics:** *"When semester mid-terms conclude, I want question-level performance mapped automatically to Course Outcomes (CO1–CO5), so that our department produces audit-ready NBA accreditation reports without weeks of faculty Excel drudgery."*
* **Student:** *"When internal marks are announced, I want to see question-wise marks and exact teacher-approved feedback, so that I understand where I lost marks and how to improve before final exams."*

### 2.2 Key User Journeys

#### UJ-1: Prof. Sharma Configures Assessment & Rubric
* **Persona & Context:** Dr. Sharma, Associate Professor of Computer Science, setting up Mid-Term 1 for "Data Structures & Algorithms" (60 students).
* **Entry State:** Authenticated via college email on Web Dashboard.
* **Path:**
  1. Creates Assessment: Selects Course `CS201`, names "Mid-Term 1", sets Total Marks = `30`, Date = `2026-11-05`.
  2. Enters 4 Questions: Sets max marks (e.g., Q1 = 5, Q2 = 10, Q3 = 5, Q4 = 10).
  3. Configures Rubric: For Q1 (AVL Tree balancing), enters 3 criteria: (a) Definition of balance factor [1 mark], (b) Left-Right rotation case [2 marks], (c) Alternative balance condition accepted [2 marks]. Maps Q1 to `CO2` and Bloom's Level `L3`.
* **Climax:** System validates that sum of maximum marks equals 30 and locks the evaluation rubric.
* **Resolution:** Dr. Sharma is given an assessment upload link and a printable cover-page QR template if needed.

#### UJ-2: Batch Answer Sheet Ingestion & Quality Validation
* **Persona & Context:** Departmental Lab Assistant uploading batch scans from the office ADF scanner.
* **Entry State:** Authenticated as Teacher/Assistant, viewing Assessment `CS201 Mid-Term 1`.
* **Path:**
  1. Uploads a single merged 240-page PDF containing 60 student booklets (4 pages each).
  2. Intake pipeline initiates validation: checks PDF resolution (min 150 DPI), page count parity, and splits documents into student booklet units.
  3. System flags 2 booklets with faint/low-contrast pencil writing and 1 booklet with an unrecognized student roll number.
* **Climax:** Intake dashboard shows: `57 Booklets Ready for AI Processing, 3 Booklets Require Triage`.
* **Resolution:** Assistant verifies the 3 flagged roll numbers manually on-screen in under 60 seconds; all 60 booklets transition to `Processing`.

#### UJ-3: Teacher Evaluates with Split-Screen AI Copilot
* **Persona & Context:** Dr. Sharma reviewing student answer booklets from his laptop.
* **Entry State:** Authenticated, opens "Evaluation Workbench" for `CS201 Mid-Term 1`.
* **Path:**
  1. Left Pane displays original high-resolution scanned page; Right Pane displays Question 1 rubric, provisional scores, and AI reasoning.
  2. For Q1, AI awards 4/5 marks: highlights the handwritten text for "Balance factor = height(left) - height(right)" [1 mark] and rotation steps [2 marks], but notes alternative case was only partially addressed [1/2 marks].
  3. Dr. Sharma agrees with Q1, clicks `Confirm Mark` (or presses shortcut `Spacebar`).
  4. On Q2 (Hand-drawn B-Tree diagram), AI displays a warning: `[Low Confidence Diagram: Spatial Verification Required]`. Provisional score set to `Unassigned`.
  5. Dr. Sharma inspects the drawing, enters `8/10`, types quick feedback: *"Leaf node split incorrect on key 45"*, and clicks `Save`.
* **Climax:** Cover page mark total updates in real-time from `0/30` to `24/30` via deterministic addition.
* **Resolution:** Dr. Sharma approves the booklet; system advances to booklet 2/60 automatically.

#### UJ-4: Student Views Feedback & Raises Inquiry
* **Persona & Context:** Rahul, 3rd-year student checking his internal assessment score.
* **Entry State:** Authenticated via student portal with Roll Number OTP.
* **Path:**
  1. Navigates to `CS201 Mid-Term 1`. Total score displayed: `24/30`.
  2. Expands Question 2: Sees original scanned diagram alongside teacher comment: *"Leaf node split incorrect on key 45"*.
  3. Notices Question 4 calculation was marked correct in text but awarded 3/5 marks.
  4. Clicks `Request Mark Clarification`, selects Question 4, enters note: *"Formula and final value match model answer, requesting review of step 3."*
* **Climax:** Clarification request is logged with timestamp and queued in Dr. Sharma's review inbox.
* **Resolution:** Dr. Sharma receives an alert, re-inspects Q4, adjusts score by +1 mark, and Rahul receives an updated notification.

---

## 3. Glossary

* **Assessment:** An internal examination instance (e.g., Mid-Term 1, Unit Test 2) tied to a specific Course.
* **Course:** An academic subject offering (e.g., `CS201 — Data Structures`).
* **Answer Booklet:** The physical or scanned multi-page paper submission belonging to one Student for an Assessment.
* **Marking Scheme:** The official question-by-question scoring rules, including maximum marks, step criteria, and accepted alternatives.
* **Rubric Criterion:** An individual sub-component of a question's marking scheme with designated marks (e.g., "State Ohm's Law: 1 Mark").
* **Provisional Mark:** A tentative score and explanation generated by AI. It has zero legal/academic standing until approved by a Teacher.
* **Approved Mark:** A final score validated, edited, or signed off by an authorized Teacher.
* **Course Outcome (CO):** An institutional learning objective defined under Outcome-Based Education (OBE) guidelines (e.g., `CO1: Understand tree data structures`).
* **Bloom's Taxonomy Level:** Cognitive classification of questions (`L1: Remember` to `L6: Create`).
* **Re-Evaluation Request (Clarification Inquiry):** A structured query submitted by a student requesting the instructor to re-examine a specific question's score.

---

## 4. Features & Functional Requirements

```
┌────────────────────────────────────────────────────────────────────────┐
│                        OCERAA FUNCTIONAL MODULES                       │
├───────────────────┬───────────────────┬────────────────────────────────┤
│ Module A: Auth &  │ Module B: Classes │ Module C: Answer-Sheet Intake  │
│ Role Access       │ & Question Rubric │ & Validation                   │
├───────────────────┼───────────────────┼────────────────────────────────┤
│ Module D: AI      │ Module E: Teacher │ Module F: Student Results &    │
│ Evaluation Engine │ Review Workbench  │ Re-Evaluation Inquiries        │
├───────────────────┴───────────────────┴────────────────────────────────┤
│ Module G: Outcome-Based Education (NBA CO-PO) & Misconception Analytics│
└────────────────────────────────────────────────────────────────────────┘
```

### 4.1 Module A: Authentication & Role-Based Access Control (RBAC)
**Description:** Manages multi-tenant institutional isolation and role-based permissions across Institution Administrators, Teachers, and Students. Realizes UJ-1, UJ-4.

#### FR-1: Role-Based User Access
The system must enforce three distinct role types: `Institution_Admin`, `Teacher`, and `Student`.
* **Consequences:**
  * `Institution_Admin` can manage departments, assign teacher accounts, and view institution-wide CO attainment.
  * `Teacher` can create courses, assessments, upload scans, review marks, and publish results only for courses where they are assigned instructor.
  * `Student` can view only their own approved answer sheets and results; cannot view peers' submissions or unapproved provisional marks.
* **Out of Scope:** Multi-factor hardware security keys (FIDO2) in MVP; email OTP or password authentication is standard.

#### FR-2: Institutional Data Isolation
Every data record (Course, Assessment, Booklet, Mark) must belong to a single `Institution_ID`.
* **Consequences:**
  * Cross-tenant data leakage is prevented at the database query layer.
  * Direct API requests targeting another institution's assessment return `403 Forbidden`.

---

### 4.2 Module B: Classes, Assessments & Rubric Configuration
**Description:** Allows instructors to define courses, assessments, and multi-criteria marking rubrics. Realizes UJ-1.

#### FR-3: Course & Student Enrollment Management
Teachers and Admins can create courses and enroll students via CSV batch upload (Columns: `Roll_Number`, `Full_Name`, `Email`).
* **Consequences:**
  * System rejects CSV rows with duplicate roll numbers within the same course.
  * Teachers can archive completed courses without deleting historical assessment data.

#### FR-4: Assessment & Rubric Builder
Teachers can configure an assessment with question-wise maximum marks, criteria, accepted alternative solutions, and outcome tags.
* **Consequences:**
  * Each question must define: `Question_Number`, `Max_Marks`, `CO_Tag` (e.g., CO1–CO6), and `Blooms_Level` (L1–L6).
  * Teachers can add multiple sub-criteria per question with fractional points (e.g., 0.5, 1.0, 2.5 marks).
  * System enforces that the sum of sub-criteria marks strictly equals the question's `Max_Marks`.
  * Total Assessment marks are computed deterministically as the sum of all question max marks.

---

### 4.3 Module C: Answer-Sheet Intake & Processing Validation
**Description:** Handles the ingestion, validation, and layout preparation of scanned student papers. Realizes UJ-2.

#### FR-5: Scanned PDF Batch Upload
Teachers can upload single-student PDFs or multi-student batched PDFs (up to 300 pages or 100 MB per batch).
* **Consequences:**
  * System validates file MIME type strictly as `application/pdf`.
  * Upload displays real-time progress percentage and total page count.
  * Files exceeding 100 MB or containing password protection are rejected immediately with descriptive error messages.

#### FR-6: Page Quality & Legibility Pre-Check
The intake pipeline must inspect uploaded pages for minimum resolution, blur, skew, and darkness.
* **Consequences:**
  * Scans below 150 DPI or severely underexposed pages are flagged as `Warning: Poor Legibility`.
  * Skewed pages are automatically rotated to 0°, 90°, 180°, or 270° orientation.
  * Flagged unreadable pages are presented in a "Triage Queue" for teacher inspection prior to AI evaluation.

#### FR-7: Student Booklet Segmentation
The system must segment multi-page PDF batches into distinct student booklets based on configured page counts (e.g., 4 pages/student) or cover-page QR markers.
* **Consequences:**
  * Each booklet is bound to a single enrolled `Student_ID`.
  * If page count per student does not match the assessment template, the batch pauses and prompts the user to rectify page splits.

---

### 4.4 Module D: AI-Assisted Evaluation Engine
**Description:** Transcribes handwriting, compares answers against the rubric, and proposes structured provisional marks. Realizes UJ-3.

#### FR-8: Provisional Rubric Scoring with Grounded Evidence
The AI engine must evaluate student answers against teacher criteria and return criterion-wise scores with verbatim quotes or spatial bounding coordinates.
* **Consequences:**
  * AI returns structured JSON: `{question_id, criterion_id, awarded_marks, max_marks, confidence_score, evidence_quote, explanation}`.
  * The system validates that `awarded_marks <= max_marks` and `awarded_marks >= 0`. Any score violating bounds is rejected by the backend.
  * If a student's answer uses an alternative accepted solution specified in the rubric, full partial credit is allocated.

#### FR-9: Uncertainty & Diagram Fallback Flagging
The system must automatically flag low-confidence evaluations and complex hand-drawn diagrams for mandatory human review.
* **Consequences:**
  * If OCR/transcription confidence falls below 70%, or if a question contains an unverified freehand schematic/diagram, the question status is set to `Needs_Teacher_Review`.
  * The provisional score for flagged questions defaults to `Unassigned` or displays an explicit visual caution badge in the UI.

#### FR-10: Strict Non-Publication of Provisional Marks
Provisional marks must remain hidden from students until explicitly approved by the instructor.
* **Consequences:**
  * API endpoints serving student results return `404 Not Found` or `Status: In Grading` as long as an assessment is in provisional state.
  * Only `Teacher` and `Institution_Admin` can view provisional scores.

---

### 4.5 Module E: Teacher Review Workbench
**Description:** The core user interface where teachers review scans, adjust marks, and approve final grades. Realizes UJ-3.

#### FR-11: Synchronized Split-Screen Review
The web application must present a split-screen interface displaying the scanned student answer sheet on the left and the interactive evaluation card on the right.
* **Consequences:**
  * Clicking an AI evidence explanation automatically scrolls and highlights the corresponding region on the scanned PDF.
  * Zoom, pan, and page-flipping controls respond in <100ms.

#### FR-12: Single-Click Override & Custom Feedback
Teachers can override any criterion mark, add general or inline annotations, and re-total the question.
* **Consequences:**
  * Teacher mark overrides instantly update the question total and cover sheet total via client-side deterministic addition.
  * Teachers can type custom comments (e.g., *"Show intermediate derivation steps next time"*).

#### FR-13: Audit Provenance & Change Logging
The system must record an immutable audit entry whenever a mark or comment is edited.
* **Consequences:**
  * Audit log captures: `Timestamp`, `User_ID`, `Question_ID`, `Previous_Score`, `New_Score`, and `Action_Type` (`AI_Generated`, `Teacher_Approved`, `Teacher_Overridden`).
  * Historical revisions are visible to the instructor.

#### FR-14: Batch Assessment Finalization & Approval
Teachers can approve individual student booklets or execute `Approve All Uncontested Booklets` once all flagged questions have been verified.
* **Consequences:**
  * System prevents batch finalization if any question remains in `Unassigned` or `Pending Triage` status.
  * Final approval transitions booklet status from `Provisional` to `Approved`.

---

### 4.6 Module F: Student Results & Re-Evaluation Clarifications
**Description:** Delivers secure, transparent results to students and enables a structured clarification channel. Realizes UJ-4.

#### FR-15: Secure Result Release
Once an assessment is finalized, the teacher can toggle `Publish Results to Students`.
* **Consequences:**
  * Enrolled students receive access to view their marked booklet with question-wise scores and teacher comments.
  * Unenrolled students or students from other batches cannot access results.

#### FR-16: Structured Re-Evaluation Inquiry Workflow
Students can submit a clarification inquiry for up to 2 specific questions within 5 calendar days of result publication.
* **Consequences:**
  * Student must select the question number and provide a written explanation (max 300 characters).
  * System limits submissions to one inquiry per student per assessment to prevent spam.
  * The inquiry appears in the teacher's "Pending Clarifications" queue.
  * Teacher can accept (adjusting mark) or dismiss (with explanation). Re-evaluation outcomes update the audit log.

---

### 4.7 Module G: Outcome-Based Education (OBE) & Misconception Analytics
**Description:** Generates mandatory accreditation attainment matrices and departmental diagnostic insights.

#### FR-17: Automated NBA/NAAC Course Outcome (CO) Attainment Export
The system must aggregate student scores by Question and Course Outcome, calculating percentage attainment against institutional benchmarks (e.g., >60% marks = attained).
* **Consequences:**
  * Teachers can download an audit-ready Excel (`.xlsx`) sheet containing the full CO attainment matrix and Bloom's distribution.
  * Zero manual Excel formula calculation required by the faculty.

#### FR-18: Question-Wise Misconception & Error Analytics
The system must analyze recurring deductions across the student cohort and summarize common conceptual gaps.
* **Consequences:**
  * Dashboard displays: Question Average, Difficulty Index, and Top 3 Recurring Deduction Reasons (e.g., *"42% of students missed the boundary condition in Q3"*).

---

## 5. Non-Functional Requirements (NFRs)

### 5.1 Performance & Latency
* **NFR-P1 (Workbench Responsiveness):** The on-screen review workbench must render high-resolution scanned PDF pages in **<500ms** on standard broadband connections (min 10 Mbps).
* **NFR-P2 (AI Ingestion Throughput):** Processing a 60-student batch (4 pages/student, 240 total pages) through OCR, segmentation, and provisional scoring must complete within **<15 minutes**.
* **NFR-P3 (Concurrent Review):** The system must support up to 50 faculty members evaluating papers simultaneously without UI lag or degradation.

### 5.2 Security & Data Privacy (DPDP Act 2023)
* **NFR-S1 (Data Residency):** All database records, scanned answer booklets, and temporary files must be hosted strictly within servers located in India (e.g., AWS `ap-south-1` Mumbai / GCP `asia-south1`).
* **NFR-S2 (Zero Model Training):** Cloud LLM and Vision API connections must use enterprise zero-data-retention (ZDR) endpoints. Student answer sheets and handwriting must **never** be stored, cached, or utilized by foundation model providers for training.
* **NFR-S3 (Encryption at Rest and in Transit):** All answer sheet PDFs and student marks must be encrypted at rest using AES-256 and in transit using TLS 1.3. Scanned PDFs are accessible only via time-limited pre-signed URLs (max TTL 15 minutes).
* **NFR-S4 (PII Masking):** When sending image snippets to vision models for rubric matching, student roll numbers and names on cover pages must be masked from the vision payload where feasible.

### 5.3 Reliability & Data Integrity
* **NFR-R1 (Deterministic Score Integrity):** All totals and grade sums must be computed via server-side integer/fixed-decimal arithmetic. Floating-point roundoff errors are prohibited.
* **NFR-R2 (Backup & Disaster Recovery):** Daily automated encrypted backups of assessment data with a Recovery Point Objective (RPO) of <1 hour and Recovery Time Objective (RTO) of <4 hours.

### 5.4 Accessibility & UI Standards
* **NFR-A1 (Keyboard Accessibility):** The teacher evaluation workbench must support 100% keyboard-only grading navigation (e.g., `Tab` to navigate criteria, `0–9` to enter marks, `Spacebar` to confirm, `Right Arrow` for next booklet).
* **NFR-A2 (Visual Contrast):** High-contrast UI adhering to WCAG 2.1 AA guidelines, with support for zoomed document viewing up to 300% without distortion.

---

## 6. Permissions & RBAC Matrix

| Feature / Action | Institution Admin | Teacher (Assigned) | Teacher (Unassigned) | Student (Enrolled) | Student (Unenrolled) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Manage Department & Courses** | ✅ Full | ❌ None | ❌ None | ❌ None | ❌ None |
| **Create Assessment & Rubric** | ✅ View / Edit | ✅ Full | ❌ None | ❌ None | ❌ None |
| **Upload Answer Sheet Scans** | ✅ Full | ✅ Full | ❌ None | ❌ None | ❌ None |
| **View Provisional AI Scores** | ✅ Full | ✅ Full | ❌ None | ❌ None | ❌ None |
| **Edit Marks & Approve Booklet** | ❌ Audit Only | ✅ Full | ❌ None | ❌ None | ❌ None |
| **Publish Results to Students** | ❌ None | ✅ Full | ❌ None | ❌ None | ❌ None |
| **View Published Results** | ✅ View | ✅ View | ❌ None | ✅ Own Result Only | ❌ None |
| **Submit Re-Eval Inquiry** | ❌ None | ❌ None | ❌ None | ✅ Own Assessment | ❌ None |
| **Export NBA CO-PO Attainment** | ✅ Full | ✅ Full | ❌ None | ❌ None | ❌ None |

---

## 7. Error & Empty States

| State / Trigger | System Behavior & User Experience |
| :--- | :--- |
| **Empty Course State** | Dashboard displays illustration with a clear call-to-action: *"No assessments created yet. Click 'Create Assessment' to set up your first mid-term."* |
| **Corrupted / Password-Protected PDF** | Upload pauses; immediate toast alert: *"Upload Failed: File 'batch_01.pdf' is password protected or unreadable. Please remove password and re-upload."* |
| **Page-Count Mismatch During Batch Split** | Intake displays split visualizer: *"Expected 4 pages per student (total 240), but detected 242 pages. 2 extra pages detected near Student #14. Please adjust page boundaries."* |
| **Vision API Rate-Limit / Timeout** | System queues the affected booklet for background retry with exponential backoff (max 3 retries); displays non-blocking badge: *"AI analysis pending for 2 booklets — retrying."* |
| **Exceeding Question Max Marks** | Input box turns red; helper text displays: *"Mark cannot exceed maximum question marks (5.0)."* Save button remains disabled. |

---

## 8. Success Metrics & Counter-Metrics

### Primary Success Metrics
* **SM-1 (Grading Velocity):** Reduce average grading time per 60-paper batch from **4.0 hours (manual) to ≤1.25 hours (Oceraa)**. Validates FR-11, FR-12.
* **SM-2 (Totaling Defect Rate):** **0.0% arithmetic totaling discrepancies** on all approved marksheets. Validates FR-4, FR-12.
* **SM-3 (OBE Reporting Adoption):** **100% of pilot faculty** successfully export their NBA Course Outcome matrix without supplementary Excel manipulation. Validates FR-17.

### Secondary Metrics
* **SM-4 (AI Rubric Alignment Rate):** Teachers accept **≥75% of provisional marks** on standard theoretical/conceptual questions without score modification. Validates FR-8.
* **SM-5 (Re-Evaluation Cycle Reduction):** Re-evaluation inquiry resolution turnaround reduced from **3 weeks to <48 hours**. Validates FR-16.

### Counter-Metrics (Do NOT Optimize)
* **SM-C1 (Do Not Optimize Over-Acceptance):** AI recommendation acceptance rate must **NOT exceed 95%**. If acceptance exceeds 95%, it indicates that faculty are "rubber-stamping" AI suggestions without reading the student's handwritten work, compromising academic rigor.
* **SM-C2 (Do Not Rush Ingestion at Quality's Expense):** Ingestion speed must not compromise OCR resolution or image filtering quality.

---

## 9. Scope Boundaries: In-Scope vs. Explicit Non-Goals

```
┌───────────────────────────────────────┬───────────────────────────────────────┐
│           MANDATORY MVP SCOPE         │       EXPLICIT OUT-OF-SCOPE (NON-GOALS)│
├───────────────────────────────────────┼───────────────────────────────────────┤
│ • Split-screen web evaluation viewer  │ • No automated semester-end university│
│ • 4–8 page internal mid-term booklets │   exam grading                        │
│ • Provisional AI rubric scoring       │ • No autonomous unreviewed marks pub. │
│ • Teacher single-click override       │ • No video class / conferencing tools │
│ • 100% arithmetic totaling validation │ • No assignment dropboxes or chat LMS │
│ • NBA/NAAC CO-PO attainment export    │ • No mobile apps (native iOS/Android) │
│ • Student result view & inquiry queue │ • No complex microservice deployments │
│ • Audit change log                    │ • No automated essay generation       │
└───────────────────────────────────────┴───────────────────────────────────────┘
```

---

## 10. Contradictions, Missing Requirements, & Assumptions for User Approval

> [!IMPORTANT]
> The following 4 items represent critical architectural forks and contradictions between the initial brief and the PRD functional specification that require your explicit confirmation before finalizing:

### Contradiction 1: Student Re-Evaluation Portal vs. Pilot Simplicity
* **The Conflict:** In the product brief, we marked a student-facing re-evaluation portal as an explicit Non-Goal for MVP to prevent institutional anxiety during early department pilots. However, Functional Area F in your prompt explicitly requests: *"Allow students to request re-evaluation."*
* **Proposed Resolution:** In the MVP, implement this not as a contentious "appeal/re-evaluation dispute" portal, but as a lightweight **"Mark Clarification Inquiry"** (students can select a question, view the teacher's comment, and submit a 300-character clarification note within 5 days). Does this strike the right balance?

### Contradiction 2: Student Authentication Overhead for Small Pilot
* **The Conflict:** Full student authentication (sign-up, login, password recovery, session handling) for 120 students in a 1-department pilot introduces significant onboarding friction.
* **Proposed Resolution:** For the pilot, allow students to access their approved digital copy via a secure, time-limited **College Email OTP magic-link**, avoiding the overhead of managing 120 permanent student passwords.

### Missing Requirement 1: Scanning Responsibility & Page Format
* **The Gap:** The PRD assumes 4–8 page internal test booklets scanned via an office Automatic Document Feeder (ADF) multi-function printer.
* **Assumption:** The pilot department already possesses a high-speed duplex scanner or office Xerox machine capable of outputting a multi-page PDF. If not, the founding team must provide scanning hardware support during the pilot.

### Missing Requirement 2: Offline / On-Premise Evaluation
* **The Gap:** Some autonomous colleges have internet firewalls or policies restricting internal test papers from leaving the campus intranet.
* **Assumption:** The pilot institution permits encrypted, zero-retention transit to cloud vision APIs hosted in India regions (AWS Mumbai / GCP Delhi). On-premise air-gapped LLM deployment is deferred to post-MVP.

---

## 11. Assumptions Index

* `[ASSUMPTION: RBAC-1]` Email-based OTP is sufficient for student result viewing; dedicated student password management is deferred.
* `[ASSUMPTION: INTAKE-1]` Answer booklets for internal tests are 4 to 8 pages in length and can be unstapled or fed through standard ADF scanners.
* `[ASSUMPTION: AI-1]` Freehand complex engineering diagrams cannot be graded reliably by AI and must be flagged for manual teacher scoring.
* `[ASSUMPTION: PRIVACY-1]` Student roll numbers can be masked from vision model prompts to ensure DPDP Act 2023 compliance.
* `[ASSUMPTION: COMPLIANCE-1]` Private autonomous engineering colleges prioritize NBA/NAAC Course Outcome reporting over general LMS features.
