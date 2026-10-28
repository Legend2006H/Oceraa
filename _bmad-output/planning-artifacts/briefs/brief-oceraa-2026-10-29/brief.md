---
title: 'Product Brief: Oceraa — AI-Assisted Internal Assessment Copilot'
status: 'draft'
created: '2026-10-29'
updated: '2026-10-29'
author: 'BMad Product Analyst'
project: 'oceraa'
target_segment: 'Autonomous Engineering & STEM Colleges in India'
---

# Product Brief: Oceraa

> **An On-Screen Evaluation Copilot for Continuous Internal Assessments with Automated NBA/NAAC Outcome Attainment**

---

## 1. Product Vision & Problem Statement

### Vision
To free engineering educators from uncompensated administrative grading fatigue, enabling faster, transparent rubric-based feedback for students while effortlessly automating accreditation compliance for institutions.

### Problem Statement
In Indian autonomous engineering colleges, faculty must evaluate **120+ handwritten theory test papers per subject 2 to 3 times every semester** for Continuous Internal Evaluation (CIE / Mid-Terms). 

* **Unpaid Workload:** Unlike external semester-end university exams where evaluators receive per-paper remuneration (₹15–₹35/paper), internal assessments offer **zero extra compensation**.
* **Grading Inconsistency & Black-Box Marking:** Faced with tight deadlines alongside teaching loads, teachers skim answers. Totaling mistakes on cover sheets are common, and students rarely receive granular feedback explaining why marks were deducted.
* **The Accreditation Burden (NBA / NAAC):** The National Board of Accreditation (NBA) mandates Outcome-Based Education (OBE). Faculty must map every single question's score to specific **Course Outcomes (COs) and Bloom’s Taxonomy levels**. Calculating this attainment across 120 students manually in Excel takes days of frustrating clerical work.

---

## 2. Primary Users, Buyers, and Stakeholders

```
┌────────────────────────────────────────────────────────────────────────┐
│                        STAKEHOLDER ECOSYSTEM                           │
├───────────────────────┬────────────────────────┬───────────────────────┤
│    The Economic Buyer │     The Primary User   │    Key Stakeholders   │
├───────────────────────┼────────────────────────┼───────────────────────┤
│ • Principal / Dean of │ • Assistant Professors │ • Head of Dept (HOD)  │
│   Academics           │ • Course Instructors   │ • Controller of Exams │
│ • Pays via NAAC / OBE │ • Evaluates mid-terms  │ • Students (consumers │
│   accreditation budget│   & unit tests         │   of final feedback)  │
└───────────────────────┴────────────────────────┴───────────────────────┘
```

* **Primary User (The Teacher):** Assistant Professors and Lecturers who evaluate internal exams. They want to cut grading time by 60%, avoid totaling arithmetic errors, and finish their rubric entry quickly.
* **The Economic Buyer (Dean of Academics / Principal):** Holds discretionary institutional software budget. Cares about institutional ranking, timely marks submission, and generating verifiable audit trails for upcoming NBA visits.
* **Department Influencer (HOD):** Responsible for faculty workload balance and consolidated departmental CO-PO attainment sheets.
* **Secondary Beneficiary (The Student):** Receives transparent, question-wise rubric feedback showing exactly which key concepts were awarded or missed.

---

## 3. Current Workflow vs. Oceraa Workflow

### Current Workflow (Status Quo)
1. Teacher drafts question paper and a loose marking scheme.
2. Students write answers in 4–8 page physical mid-term booklets.
3. Teacher carries bundles home, grades manually with a red pen, tallies marks on the cover page (frequently miscalculating totals).
4. Teacher manually inputs question-by-question marks into complex departmental Excel spreadsheets for CO-PO attainment calculation.
5. Graded physical booklets are distributed in class; students crowd the desk to dispute marks and totaling errors.

### Oceraa Workflow
1. **Setup:** Teacher uploads the Question Paper, Model Answer / Rubric, and assigns CO/Bloom tags per question (takes 3 minutes).
2. **Batch Upload:** Physical booklets (4–8 pages) are scanned via office feeder scanner or departmental scanner into a multi-page PDF batch.
3. **AI Pre-Analysis:** Oceraa transcribes student handwriting, isolates questions, and drafts **provisional marks** alongside highlighting where rubric points were met.
4. **Teacher Review & Approval (Human-in-the-Loop):** The teacher opens the on-screen evaluation interface, reviews the provisional marks, adjusts scores with a single click where needed, and clicks **Approve**.
5. **Instant Compliance Export:** With one click, the teacher exports the completed marks list and the **NBA Course Outcome Attainment Matrix**.

---

## 4. Core Value Proposition & Differentiation

### Value Proposition
* **For Faculty:** Cuts internal exam grading time from 4 days to 4 hours; completely eliminates manual mark-tallying and Excel data entry.
* **For Institutions:** Solves the #1 faculty headache in NBA compliance by automating question-level Outcome Attainment tracking.

### Differentiation Against Existing Alternatives
* **Vs. Enterprise OSM (TCS iON, MeritTrac, Eklavvya):** Enterprise OSM systems cost tens of lakhs, require lengthy government tender cycles, and do **zero automated grading** (teachers still manually read and grade every page). Oceraa is lightweight, cloud-based, and includes AI rubric pre-scoring.
* **Vs. Consumer Copy-Checking Apps (Evalezy, GradeSense):** Generic copy-checking tools engage in a ₹1/page price race for school homework. Oceraa focuses strictly on **Engineering / STEM Higher-Ed** with integrated **Outcome-Based Education (OBE) analytics**.
* **Vs. Gradescope:** Gradescope is billed in USD and designed for US homework formats; Oceraa natively understands Indian university rubric structures, university marks caps, and NBA attainment requirements.

---

## 5. Proposed MVP Scope & Explicit Non-Goals

### In-Scope for MVP
* **Web-Based On-Screen Evaluation Interface:** Fast, responsive split-screen viewer (scanned paper on the left, rubric + provisional score card on the right).
* **AI Rubric Copilot (Provisional Only):** Transcribes handwritten text and mathematical formulas; suggests step-wise scores based on teacher criteria with visual evidence quotes.
* **Single-Click Override & Human Approval:** Teacher can adjust any mark or comment instantly; no mark is final without teacher approval.
* **Automated Totaling & Grade Verification:** Guarantees zero arithmetic errors on cover page totals.
* **NBA Course Outcome (CO-PO) Export:** Automatically generates Excel / CSV attainment reports mapped to course outcomes.
* **Short Booklet Focus:** Optimized for 4–8 page internal continuous assessment booklets (not 32-page university booklets).

### Explicit Non-Goals (What We Will NOT Build)
* ❌ **No Autonomous Grading:** Oceraa will **never** finalize or publish marks without explicit human teacher verification.
* ❌ **No University End-Semester / Board Exams:** We deliberately avoid high-stakes semester-end exams, secrecy cells, and tender bidding.
* ❌ **No Student Grade Contestation Portal in MVP:** Students will not contest marks inside the software during pilot stages to avoid creating institutional panic.
* ❌ **No LMS / Homework / Notes Bloat:** No video classes, assignment dropboxes, chat rooms, or attendance tracking. We do one thing: exam grading and outcome reporting.
* ❌ **No Promises of Eliminating Bias or Flawless Handwriting Recognition:** We position the AI as an *accelerator for the teacher*, not an infallible judge.

---

## 6. Main User Journeys

### Journey 1: Course Instructor (Teacher)
1. Logs into Oceraa web portal; creates "Mid-Term 1 — Database Systems".
2. Inputs 5 questions, total marks (e.g., 30 marks), and attaches a brief rubric or bulleted answer key.
3. Uploads scanned batch PDF (60 students).
4. System segments student submissions and presents the On-Screen Workspace.
5. Teacher reviews student 1: Question 1 asks for "B-Tree vs B+ Tree differences". AI highlights 4 matching bullet points in the handwriting and suggests 4/5 marks. Teacher nods, clicks next.
6. On Question 3, AI failed to understand a messy hand-drawn diagram. Teacher overrides score from 2/5 to 4/5 in 2 seconds.
7. Teacher clicks **"Publish Batch"**; summary report and marksheet are downloaded.

### Journey 2: Head of Department (HOD)
1. Opens departmental dashboard; sees evaluation completion status for all 6 departmental courses.
2. Downloads accredited NBA CO Attainment report across all sections with zero follow-up emails needed.

---

## 7. Key Assumptions & Research Validation

| Assumption | Status from Research | Design Implication |
| :--- | :--- | :--- |
| *Colleges will buy an AI grading tool* | **False for general grading; True for accreditation.** | Position as an NBA/NAAC attainment solution, funded from accreditation budgets. |
| *Teachers want fully automated grading* | **False.** Evaluators demand final control and fear liability. | All AI scores are strictly *provisional drafts*. |
| *Vision-LLMs can grade freehand engineering diagrams accurately* | **False.** High error rate on complex schematics. | Explicitly flag hand-drawn diagrams for mandatory teacher review; do not auto-score unverified schematics. |
| *Scanning 30-page booklets is acceptable* | **False.** Physical scanning friction is fatal for long books. | Scope MVP strictly to **4–8 page internal tests** (easily fed through standard office ADF scanners). |

---

## 8. Major Risks, Legal Guardrails, & Constraints

1. **Physical Scanning Friction (Operational Risk):** If the department has no high-speed scanner, manual scanning by phone will create friction.  
   *Mitigation:* Partner only with departments that already possess an Automatic Document Feeder (ADF) multi-function office printer.
2. **DPDP Act 2023 & Student Data Privacy:** Colleges are Data Fiduciaries; student exam data cannot be leaked or used to train public models.  
   *Mitigation:* Utilize enterprise zero-data-retention (ZDR) APIs (e.g., Azure OpenAI / Google Cloud Vertex AI enterprise) with student roll numbers masked before processing.
3. **API Cost vs. Unit Economics:** Processing high-res multi-page vision tokens can erode margins.  
   *Mitigation:* Two-stage pipeline: perform lightweight OCR/text transcription first; call high-parameter vision LLM only on designated diagram/equation crops.

---

## 9. Initial Success Metrics (Pilot KPIs)

1. **Teacher Time Savings:** **>60% reduction** in total grading time per batch (from ~4 hours per 60 papers down to <1.5 hours).
2. **AI Recommendation Acceptance Rate:** Teachers accept or make minor adjustments to **>75% of provisional marks** on non-diagram theory questions.
3. **Totaling Error Rate:** **0% arithmetic errors** on consolidated mark sheets.
4. **Accreditation Export Adoption:** 100% of pilot faculty successfully export their NBA Course Outcome sheets without manual Excel manipulation.
5. **Pilot-to-Paid Conversion:** At least 1 college department signs a letter of intent (LOI) or pays a nominal pilot fee (₹15,000–₹25,000 per department per semester).

---

## 10. Future Roadmap (Post-MVP)

* **Phase 2 (Semester 2):** Automated student PDF distribution with individualized feedback comments; mobile scanning companion app for departmental lab assistants.
* **Phase 3 (Year 2):** Institution-wide ERP integrations (e.g., CollPoll, Contineo, MasterSoft); support for multi-section moderation and cross-evaluator standardization.
* **Phase 4 (Year 3):** Historical question paper bank analytics, predictive student failure intervention alerts, and AI-assisted rubric generation based on previous syllabus cycles.
