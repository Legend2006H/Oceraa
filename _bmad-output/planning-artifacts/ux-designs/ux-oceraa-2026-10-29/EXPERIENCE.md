---
name: Oceraa Experience Spine
status: draft
sources:
  - _bmad-output/planning-artifacts/prds/prd-oceraa-2026-10-29/prd.md
  - _bmad-output/planning-artifacts/briefs/brief-oceraa-2026-10-29/brief.md
updated: 2026-10-29
---

# Oceraa — Experience Spine

> **How Oceraa Works:** Information architecture, behavioral patterns, interaction states, accessibility, and detailed user flows for the AI-Assisted Examination Evaluation Platform.

---

## 1. Foundation

* **Form Factor:** Responsive Web Application.
  * **Teacher Persona:** Desktop-first (optimized for 1280px to 1920px viewports with mouse/trackpad and full keyboard navigation for bulk grading).
  * **Student Persona:** Mobile-first responsive web (optimized for 375px to 430px smartphone viewports for reviewing marks and raising inquiries).
* **UI System:** Built on `shadcn/ui` components styled with Tailwind CSS, strictly implementing the token palette defined in [`DESIGN.md`](file:///C:/Users/hrush/OneDrive/Desktop/oceeeee/_bmad-output/planning-artifacts/ux-designs/ux-oceraa-2026-10-29/DESIGN.md).
* **Multi-Tenancy:** Single-tenant academic isolation per institution; users operate within scoped course permissions.

---

## 2. Information Architecture (IA)

```
┌────────────────────────────────────────────────────────────────────────┐
│                        OCERAA APPLICATION IA                           │
├───────────────────────────────────┬────────────────────────────────────┤
│         TEACHER SURFACES          │          STUDENT SURFACES          │
├───────────────────────────────────┼────────────────────────────────────┤
│ T-1: Teacher Dashboard            │ S-1: Student Assessment Portal     │
│ T-2: Course & Student Roster View │ S-2: Marksheet & Evidence Viewer   │
│ T-3: Assessment & Rubric Builder  │ S-3: Clarification Inquiry Drawer  │
│ T-4: Scan Ingestion & Upload Hub  │ S-4: Inquiry Status & Outcome View │
│ T-5: Ingestion Triage & Split View│                                    │
│ T-6: Evaluation Workbench (Split) │                                    │
│ T-7: Batch Finalize & Publish Bar │                                    │
│ T-8: Re-Evaluation Review Queue   │                                    │
│ T-9: NBA/NAAC Outcome Analytics   │                                    │
└───────────────────────────────────┴────────────────────────────────────┘
```

### Surface Hierarchy Table

| Surface ID | Name | Parent / Route | Primary Purpose |
| :--- | :--- | :--- | :--- |
| **T-1** | **Teacher Dashboard** | `/teacher/dashboard` | High-level summary of active courses, pending grading batches, and inquiry alerts. |
| **T-2** | **Course Roster View** | `/teacher/courses/:id` | Course configuration, enrolled student list, and historical assessment records. |
| **T-3** | **Assessment & Rubric Builder** | `/teacher/courses/:id/assessments/new` | Multi-step form to set questions, max marks, rubrics, and CO/Bloom tags. |
| **T-4** | **Scan Ingestion Hub** | `/teacher/assessments/:id/upload` | Drag-and-drop batch PDF uploader with pre-flight resolution and page validation. |
| **T-5** | **Ingestion Triage Queue** | `/teacher/assessments/:id/triage` | Dedicated visual screen to resolve unreadable scans, page count mismatches, or unlinked roll numbers. |
| **T-6** | **Evaluation Workbench** | `/teacher/assessments/:id/grade/:bookletId` | **Core 55/45 split-screen**: original scanned PDF on left, interactive AI rubric copilot on right. |
| **T-7** | **Batch Finalize & Publish** | `/teacher/assessments/:id/summary` | Consolidated marksheet review, approval modal, and student release toggle. |
| **T-8** | **Re-Evaluation Review Queue** | `/teacher/assessments/:id/inquiries` | Inbox of student clarification requests with side-by-side comparison. |
| **T-9** | **NBA Attainment Analytics** | `/teacher/assessments/:id/analytics` | Cohort performance charts, question difficulty index, and one-click NBA Excel export. |
| **S-1** | **Student Assessment Portal** | `/student/portal` | Simple mobile dashboard listing published course results. |
| **S-2** | **Marksheet & Evidence Viewer**| `/student/assessments/:id` | Mobile-optimized view of marked booklet with question-wise scores and teacher remarks. |
| **S-3** | **Clarification Inquiry Drawer**| Overlay on `S-2` | Bottom-sheet modal to select a question and submit a 300-character clarification note. |
| **S-4** | **Inquiry Outcome View** | `/student/assessments/:id/inquiries/:qid` | Status timeline displaying teacher response and mark adjustment. |

---

## 3. Voice and Tone (Microcopy)

| Context | Do (Clear, Professional, Direct) | Don't (Vague, Over-Promising, Fluffy) |
| :--- | :--- | :--- |
| **AI Evaluation Results** | *"AI suggested 4.0/5.0 based on criteria 1 & 2. Please verify derivation."* | *"AI graded this with 100% accuracy! 🎯"* |
| **Provisional Mark Badge** | *"Provisional — Awaiting Teacher Approval"* | *"Predicted Score"* or *"Tentative Marks"* |
| **Diagram Recognition Flag** | *"Hand-drawn diagram detected. Manual evaluation required."* | *"AI cannot understand this messy drawing."* |
| **Totaling Cover Sheet** | *"Total: 24.5 / 30.0 (Deterministic verification complete)"* | *"Total marks calculated successfully."* |
| **Batch Completion** | *"All 60 booklets verified. Ready to publish results."* | *"Awesome work! You are all done! 🚀"* |
| **Student Result Release** | *"Results published. Clarification window open for 5 days."* | *"Grades are out! Check your score!"* |

---

## 4. Component Patterns & Behaviors

### 4.1 Split-Screen Synchronized Scroller
* **Visual Anchor:** Left pane (55% width) renders the original scanned PDF page at high DPI; right pane (45% width) renders the question rubric cards.
* **Behavior:** Clicking any rubric criterion card in the right pane automatically smooth-scrolls the left PDF viewer to the corresponding bounding box coordinate and renders a sky-blue highlight overlay (`{colors.highlight-match}`).
* **Keyboard Sync:** Pressing `Tab` cycles through criteria; the PDF viewer tracks the active criterion in real time.

### 4.2 Score Override Stepper
* **Visual:** An input box displaying current marks (e.g., `3.5`) flanked by `[-0.5]` and `[+0.5]` micro-stepper buttons.
* **Behavior:** 
  * Typing a number updates the score immediately.
  * Attempting to enter a value greater than `Max_Marks` or less than `0` immediately triggers an inline red border (`{colors.status-danger-border}`) and prevents progression.
  * Overriding an AI-suggested score immediately swaps the card badge from `{components.badge-provisional}` (amber dashed) to `{components.badge-approved}` (emerald solid) and logs an audit revision.

### 4.3 Ingestion Triage Splitter
* **Visual:** A thumbnail strip showing all pages in the uploaded PDF with dashed break indicators between student booklets.
* **Behavior:** If a 4-page booklet has an accidental 5th blank page, the teacher clicks the split icon between page 5 and 6 to re-align student booklet boundaries in two clicks.

---

## 5. State Patterns

| State | Screen / Component | User Experience & Visual Treatment |
| :--- | :--- | :--- |
| **Empty Dashboard** | `T-1` (Teacher Dashboard) | Clean card with an empty notebook icon: *"No courses assigned yet. Create your first course or wait for your administrator to assign you."* Primary CTA button: `+ Create Course`. |
| **Batch Processing** | `T-4` (Ingestion Hub) | Stepped progress indicator: `1. Uploading PDF (100%)` → `2. Validating Page Quality (100%)` → `3. Running OCR & Rubric Pre-Scoring (42/60 Booklets)`. Estimated time remaining displayed (e.g., *"~3 minutes remaining"*). |
| **Diagram Uncertainty** | `T-6` (Workbench) | Crimson caution pill (`{components.badge-review-required}`): `[Spatial Verification Required]`. Score input defaults to blank with focus ring; teacher must explicitly enter marks. |
| **Empty Inquiries** | `T-8` (Re-Evaluation Queue) | Shield checkmark icon: *"No pending student inquiries for this assessment. All published marks are uncontested."* |
| **Student Waiting** | `S-1` (Student Portal) | If assessment is in grading: Status pill displays `In Evaluation (Expected: 08 Nov)`. Action button is disabled with tooltip: *"Results will be visible once approved by your instructor."* |

---

## 6. Interaction Primitives & Keyboard Navigation

To ensure teachers can evaluate 60 booklets in under 90 minutes without mouse fatigue, the **Evaluation Workbench (`T-6`)** implements complete single-key keyboard bindings:

```
┌────────────────────────────────────────────────────────────────────────┐
│                   WORKBENCH KEYBOARD SHORTCUT MATRIX                   │
├───────────────────┬────────────────────────────────────────────────────┤
│ Key Binding       │ Action Executed                                    │
├───────────────────┼────────────────────────────────────────────────────┤
│ Spacebar          │ Confirm & approve all provisional marks on screen │
│ Tab / Shift+Tab   │ Cycle forward / backward through rubric criteria   │
│ 0 – 9             │ Enter direct numeric mark for active criterion    │
│ + / -             │ Increment / decrement active mark by 0.5 points    │
│ Right Arrow (→)   │ Save current booklet and load next student booklet │
│ Left Arrow (←)    │ Return to previous student booklet                 │
│ Z                 │ Toggle 2x Zoom magnifier lens on PDF cursor        │
│ C                 │ Focus feedback comment text area                   │
│ Esc               │ Dismiss dialogs or cancel active highlight         │
└───────────────────┴────────────────────────────────────────────────────┘
```

---

## 7. Accessibility Floor (WCAG 2.1 AA Compliance)

1. **Color Independence:** Status is never communicated by color alone. Every provisional mark displays both an amber background AND the literal text label *"Provisional"*; every approved mark displays both emerald green AND the text label *"Approved"*.
2. **Focus Visibility:** All interactive buttons, stepper inputs, and accordion triggers feature a high-contrast focus ring (`2px solid #2563EB` with `2px offset`).
3. **Screen Reader Landmarks:** Proper ARIA roles: `role="region" aria-label="Student Answer Sheet Viewport"` and `role="form" aria-label="Evaluation Rubric Scoring"`.
4. **Magnification & Reflow:** The document viewer supports vector zoom up to 300% without horizontal document clipping on the left viewport.

---

## 8. Detailed User Flows

### Flow 1: Teacher — Setup Course, Assessment & Rubric
1. **Screen T-1 (Dashboard):** Teacher clicks `+ New Assessment`.
2. **Screen T-3 (Builder Modal - Step 1: Info):** Selects Course `CS201`, enters Title *"Mid-Term 1"*, Date, and Total Marks = `30`. Clicks `Next`.
3. **Screen T-3 (Builder - Step 2: Questions & Rubric):**
   * Clicks `+ Add Question`.
   * Enters Question 1 text: *"Explain Dijkstra's Algorithm with pseudo-code."*
   * Sets Max Marks: `5.0`.
   * Tags: `CO3` (Design graph algorithms), Bloom's: `L3 (Apply)`.
   * Adds 3 Criteria:
     * Criterion 1: *"Initialization of distance array"* [1.5 marks].
     * Criterion 2: *"Priority queue relaxation loop"* [2.5 marks].
     * Criterion 3: *"Termination condition"* [1.0 mark].
     * Accepted Alternative: *"Adjacency list or matrix notation accepted."*
   * System real-time validation: `Criterion Sum: 5.0 / 5.0 (Valid)`.
4. Clicks `Save & Activate Assessment`. Screen redirects to `T-4` (Upload Hub).

### Flow 2: Teacher — Upload, Quality Triage & AI Processing
1. **Screen T-4 (Upload Hub):** Teacher drags and drops `CS201_MidTerm1_Scans.pdf` (60 students, 240 pages, 48 MB).
2. **Intake Processing State:** System validates PDF in 8 seconds.
   * Banner: `236 pages processed into 59 complete booklets. 1 booklet flagged.`
3. **Screen T-5 (Triage Screen):** Teacher clicks `Review Flagged Booklet`.
   * The viewer shows Student #42 has only 3 pages scanned instead of 4 (page 4 was stuck in the feeder).
   * Teacher scans the missing single page via phone/flatbed, clicks `Attach Page 4 to Booklet #42`.
   * Status resolves to `60 / 60 Complete`.
4. Teacher clicks `Start AI Evaluation`. Progress bar tracks OCR and provisional scoring (`~7 minutes`).

### Flow 3: Teacher — Split-Screen Evaluation & Final Approval
1. **Screen T-6 (Workbench):** Opens Booklet 1 of 60 (Student: *Amit Patel, Roll: 21CS042*).
   * Left pane shows Page 1 of Amit's handwritten paper.
   * Right pane shows Question 1 card with badge `[Provisional: 4.5 / 5.0]`.
   * Text snippet: *"AI matched distance array init and relaxation loop. Missing explicit queue empty check (-0.5)."*
2. Teacher reviews highlighted text on Page 1, agrees, presses `Spacebar` to confirm. Card border turns solid emerald (`[Approved: 4.5 / 5.0]`).
3. Advances to Question 2 (Circuit Diagram).
   * AI displays badge: `[Manual Review: Diagram Detected]`. Marks set to `Unassigned`.
   * Teacher examines schematic on left pane, taps `8` on numpad, adds note: *"Inductor polarity reversed"*.
4. Total on cover card calculates automatically: `26.5 / 30.0`.
5. Teacher presses `Right Arrow (→)`. Booklet 1 saves; Booklet 2 loads seamlessly in <200ms.
6. Once all 60 booklets reach `Approved` status, teacher navigates to `T-7` and clicks `Publish Results to Students`.

### Flow 4: Student — View Feedback & Submit Clarification Inquiry
1. **Screen S-1 (Student Portal):** Student (Amit) logs in via College Email OTP.
2. Sees card: `CS201 — Mid-Term 1: 26.5 / 30.0 (Class Average: 21.2)`. Clicks `View Marked Booklet`.
3. **Screen S-2 (Marksheet Viewer):**
   * Amit scrolls through his original scanned pages with teacher's red-pen style digital checkmarks.
   * Expands Question 2 (scored 8/10). Reads teacher comment: *"Inductor polarity reversed"*.
   * Expands Question 1 (scored 4.5/5.0). Notes deduction for missing queue check. Amit notices he wrote the queue check at the bottom of Page 2 with a small arrow.
4. **Screen S-3 (Inquiry Drawer):** Amit clicks `Request Clarification on Q1`.
   * Modal opens: *"Select specific question: Q1. Describe your inquiry (max 300 chars)."*
   * Amit enters: *"Queue empty check is written at bottom of Page 2 under the diagram with an arrow. Kindly check."*
   * Clicks `Submit Inquiry`. Inquiry badge updates to `Under Review`.

### Flow 5: Teacher — Resolve Inquiries & Export NBA Attainment
1. **Screen T-8 (Inquiry Inbox):** Teacher sees badge: `1 Pending Clarification`.
2. Clicks Amit Patel's request.
   * System opens split view showing Amit's note and navigates directly to Page 2.
3. Teacher spots the arrow and queue check, clicks `Edit Mark`, updates Q1 from `4.5` to `5.0`.
4. Types response: *"Verified. Mark updated to 5.0."* Clicks `Resolve & Update Grade`. Amit's total score deterministically updates to `27.0 / 30.0`.
5. **Screen T-9 (Analytics):** Teacher clicks `Export NBA Accreditation Report`.
   * System downloads `CS201_MidTerm1_NBA_CO_Attainment.xlsx` formatted with CO attainment percentages, Bloom's distribution, and student mark rosters.

---

## 9. Prioritized Screen Implementation List

```
┌────────────────────────────────────────────────────────────────────────┐
│                        PRIORITIZED SCREEN LIST                         │
├────────────┬──────────────────────────────────────────┬────────────────┤
│ Priority   │ Screen Name & Identifier                 │ Key Dependency │
├────────────┼──────────────────────────────────────────┼────────────────┤
│ **P0 (MVP)**│ T-6: Evaluation Split-Screen Workbench  │ Core Value     │
│ **P0 (MVP)**│ T-3: Assessment & Rubric Builder         │ Course Engine  │
│ **P0 (MVP)**│ T-4 & T-5: Ingestion Hub & Triage Queue  │ PDF Pipeline   │
│ **P0 (MVP)**│ T-7: Batch Finalize & Totaling Summary   │ Deterministic  │
│ **P0 (MVP)**│ S-2: Student Marksheet & Feedback View   │ Transparency   │
│ **P0 (MVP)**│ T-9: NBA Course Outcome Excel Export     │ Accreditation  │
│ **P1 (Next)│ S-3 & T-8: Clarification Inquiry Channel │ Student Voice  │
│ **P1 (Next)│ T-1 & T-2: Teacher Dashboard & Rosters   │ Navigation     │
│ **P2 (Road)│ T-9b: Cohort Misconception Clustering   │ LLM Analytics  │
│ **P2 (Road)│ S-1: Student Multi-Course Portal Hub     │ Auth Scale     │
└────────────┴──────────────────────────────────────────┴────────────────┘
```

* **P0 — Critical Path for Pilot:** Without Screens `T-3`, `T-4/5`, `T-6`, and `T-9`, the pilot cannot run. The Split-Screen Workbench (`T-6`) represents 60% of all user interaction time and must be built with maximum keyboard-driven performance.
* **P1 — Required for Complete Pilot Cycle:** Student result viewing (`S-2`) and clarification inquiries (`S-3` / `T-8`).
* **P2 — Post-Pilot Additions:** Advanced predictive misconception charts and multi-year trend analytics.
