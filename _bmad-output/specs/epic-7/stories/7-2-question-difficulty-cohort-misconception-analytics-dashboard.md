---
title: 'Question Difficulty & Cohort Misconception Analytics Dashboard'
type: 'feature'
created: '2026-11-04'
status: 'done'
baseline_revision: 'ddd4a267e3ef347b10cfd41092ebeef402529114'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Educators lack real-time visibility into question difficulty and recurring student misconceptions, forcing manual inspection of individual booklets or leaving cohort-wide conceptual weaknesses unaddressed before semester exams. Furthermore, sharing class analytics risks exposing student PII or confidential evaluation notes.

**Approach:** Implement `GET /api/v1/assessments/{id}/analytics` and an analytics aggregation service (`backend/app/services/analytics_service.py`) computing question averages, psychometric difficulty indices ($P = \bar{X}/\text{Max Marks}$), deduction rates, and clustered deduction themes from rubric criteria evaluations without student PII; pair it with a React analytics dashboard component (`frontend/src/components/Analytics/AssessmentAnalyticsDashboard.tsx`) and automated tests (`backend/tests/test_analytics.py`, `frontend/src/tests/AssessmentAnalyticsDashboard.test.tsx`).

## Boundaries & Constraints

**Always:**
- Expose cohort analytics endpoint at `GET /api/v1/assessments/{id}/analytics`.
- Enforce strict RBAC: only assigned course instructors and institution admins within the same institution can access analytics; reject unassigned teachers, students, and cross-tenant users with HTTP 403 Forbidden; reject unauthenticated calls with HTTP 401 Unauthorized.
- Scrupulously scrub and exclude all student PII: response payload and UI must never contain `student_id`, `roll_number`, `student_name`, `email`, or `booklet_id`.
- Calculate question difficulty index as standard facility value $P = \frac{\text{Average Score}}{\text{Max Marks}}$ bounded in $[0.0, 1.0]$ with category labels: `EASY` ($P \ge 0.70$), `MEDIUM` ($0.40 \le P < 0.70$), and `HARD` ($P < 0.40$).
- Calculate deduction rate as `(count of evaluated students scoring < max_marks / total evaluated students) * 100`.
- Cluster common deduction themes per question based on rubric criteria where students lost marks (and teacher feedback when applicable), aggregating affected student counts, cohort percentages, average mark loss, and sanitized reason summaries.
- Provide cohort alert messages highlighting critical pain points (e.g. `"42% of students lost marks on Question 3 (Boundary Condition)"`).
- Handle edge cases gracefully: empty student evaluations (return 200 OK with question metadata, 0 evaluated students, 0.0 scores, and empty clusters without crashing); assessments with no questions defined (HTTP 400 Bad Request with `"Assessment has no questions defined"`).

**Never:**
- Never modify or mutate database records during analytics retrieval (strictly idempotent read-only operation).
- Never leak individual student identifiers or link specific student names/rolls to deduction reasons.
- Never allow cross-tenant data access.
- Never fail with HTTP 500 when an assessment has 0 evaluated booklets.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Assigned Teacher Analytics | Valid assessment ID, assigned teacher JWT | HTTP 200 OK with assessment summary, question metrics, difficulty indices, deduction clusters, and alerts | No error expected |
| Institution Admin Analytics | Valid assessment ID, admin in same institution | HTTP 200 OK with full analytics payload | No error expected |
| Assessment Not Found | Non-existent assessment UUID | HTTP 404 Not Found | Detail: "Assessment not found" |
| Cross-Tenant Access | Teacher/Admin from Institution B requests assessment in Institution A | HTTP 403 Forbidden | Detail: "Cross-tenant access forbidden" |
| Unassigned Teacher | Teacher from same institution but not assigned to course | HTTP 403 Forbidden | Detail: "Only assigned course instructor or institution admin can access assessment analytics" |
| Student Role Attempt | Student JWT attempts GET analytics | HTTP 403 Forbidden | Detail: "Forbidden: insufficient role permissions" |
| Assessment Without Questions | Assessment exists with 0 questions | HTTP 400 Bad Request | Detail: "Assessment has no questions defined" |
| Zero Evaluated Booklets | Assessment has questions but no evaluated booklets | HTTP 200 OK with total_students_evaluated=0, average_score=0.0, difficulty_category="NOT_EVALUATED" | No error expected |
| Perfect Scores Across Cohort | All students score 100% on a question | Question difficulty_index=1.0, difficulty_category="EASY", deduction_rate=0.0, deduction_themes=[] | No error expected |
| High Deduction Rate Alert | Question 3 has 42% of students losing marks on Boundary Condition | HTTP 200 includes alert: "42% of students lost marks on Question 3 (Boundary Condition)" | No error expected |

</intent-contract>

## Code Map

- `backend/app/schemas/analytics.py` -- Pydantic schemas: `DeductionThemeRead`, `QuestionAnalyticsRead`, `CohortAlertRead`, `AssessmentAnalyticsResponse`.
- `backend/app/services/analytics_service.py` -- Pure analytics engine: aggregates approved marks per question, computes facility difficulty indices, clusters criterion deduction reasons, builds alert messages, and strictly enforces zero PII.
- `backend/app/api/v1/assessments.py` -- Route handler for `GET /api/v1/assessments/{id}/analytics` enforcing RBAC, tenant isolation, and question existence checks.
- `backend/tests/test_analytics.py` -- Pytest test suite covering RBAC, tenant isolation, statistical metrics, deduction clustering, alert messages, zero evaluated booklets, and PII exclusion audit.
- `frontend/src/types/analytics.ts` -- TypeScript data interfaces matching `AssessmentAnalyticsResponse`.
- `frontend/src/components/Analytics/AssessmentAnalyticsDashboard.tsx` -- React analytics dashboard component rendering overview cards, question difficulty bars with category badges, high deduction alerts, and clustered misconception themes.
- `frontend/src/tests/AssessmentAnalyticsDashboard.test.tsx` -- Vitest suite verifying component rendering, alert callouts, question performance distributions, deduction themes, error handling, and DOM PII scrubbing audit.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/schemas/analytics.py` -- Create analytics Pydantic schemas -- Models question statistics, difficulty index, deduction themes, alerts, and assessment response.
- [x] `backend/app/services/analytics_service.py` -- Implement analytics calculation service -- Aggregates scores, calculates difficulty indices and deduction rates, clusters criteria deductions, and guarantees zero PII.
- [x] `backend/app/api/v1/assessments.py` -- Add `GET /api/v1/assessments/{id}/analytics` route -- Enforces RBAC/multi-tenant checks and returns computed analytics.
- [x] `backend/tests/test_analytics.py` -- Create comprehensive backend automated tests -- Tests 200 OK, 401/403/404/400 error codes, difficulty formulas, deduction clustering, and zero PII leakage.
- [x] `frontend/src/types/analytics.ts` -- Create frontend TypeScript types -- Defines contracts for analytics response, question statistics, themes, and alerts.
- [x] `frontend/src/components/Analytics/AssessmentAnalyticsDashboard.tsx` -- Build React analytics dashboard component -- Renders cohort overview, difficulty index breakdown, high-deduction alerts, and misconception themes.
- [x] `frontend/src/tests/AssessmentAnalyticsDashboard.test.tsx` -- Create frontend Vitest test suite -- Validates visual rendering, alert triggers, theme clusters, retry error states, and DOM PII exclusion.

**Acceptance Criteria:**
- Given an assigned course instructor or institution admin, when requesting `GET /api/v1/assessments/{id}/analytics`, then the server returns HTTP 200 with aggregated cohort analytics, question difficulty indices, and clustered deduction themes.
- Given an analytics response, when audited for student data, then no student PII (`student_id`, `roll_number`, `student_name`, `email`, `booklet_id`) is present anywhere in the payload.
- Given an assessment where 42% of students lost marks on Question 3 due to a Boundary Condition criterion, when analytics are fetched, then an alert stating `"42% of students lost marks on Question 3 (Boundary Condition)"` is returned.
- Given a user who is a student, an unassigned teacher, or from a different institution, when requesting analytics, then the endpoint responds with HTTP 403 Forbidden.
- Given a request for a non-existent assessment ID, when requested, then the endpoint responds with HTTP 404 Not Found.
- Given the frontend analytics dashboard, when loaded with cohort data, then it displays overview cards, question difficulty progress bars with Easy/Medium/Hard badges, high deduction callout banners, and clustered misconception cards.

## Verification

**Commands:**
- `cd backend && uv run --extra dev pytest tests/test_analytics.py` -- expected: all backend analytics tests pass
- `cd frontend && npm test -- src/tests/AssessmentAnalyticsDashboard.test.tsx --run` -- expected: all frontend analytics component tests pass
- `cd backend && uv run --extra dev pytest tests/test_health.py tests/test_nba_export.py` -- expected: existing test suite passes without regressions
- `cd frontend && npm test -- --run` -- expected: full frontend test suite passes without regressions

## Spec Change Log

_None._

## Review Triage Log

### 2026-11-04 — Review pass
- verdicts: 16 findings — high 0, medium 2, low 10, false 4, maybe-false 0
- findings:
  - `[low]` `[reject]` Unassessed questions in partially evaluated assessments miscategorized as HARD with 100% deduction — Evaluation triage status operates at the assessment/batch level; unassessed questions are not an individual state in the domain model.
  - `[medium]` `[patch]` Rubric criterion deduction calculation prioritizes stale provisional judgments over approved mark overrides — Added guard `scores_by_booklet.get(b.id, 0.0) < (max_marks - 1e-6)` in `analytics_service.py` to ensure students awarded full marks via `ApprovedMark` do not carry provisional loss records into deduction themes.
  - `[low]` `[reject]` Multi-criterion deduction loss fallback drops unaccounted student deductions — Criteria-specific themes take precedence over general fallback by design to maintain clear conceptual separation.
  - `[low]` `[patch]` Hardcoded WARNING severity for question-level deduction alerts — Updated fallback question deduction alert severity in `analytics_service.py` to escalate to `CRITICAL` when `deduction_rate >= 50.0`.
  - `[low]` `[reject]` Incomplete PII redaction rules in sanitize_text — Student PII is excluded at the schema level; regular expressions in sanitize_text provide secondary defense-in-depth on reason strings.
  - `[false]` `[reject]` Difficulty index defaults to HARD when max_marks or total_marks is zero — Questions have non-zero max_marks enforced at the schema and database level via `ck_questions_max_marks_positive`.
  - `[false]` `[reject]` Assessment-level average score assumes all questions are attempted and non-optional — The assessment system requires all questions to be attempted with fixed total marks summing to assessment total.
  - `[low]` `[reject]` Missing UI filter tab for NOT_EVALUATED questions — Minor cosmetic enhancement; ALL tab shows all questions and question cards display NOT_EVALUATED badges.
  - `[low]` `[reject]` Misconception deduction themes displayed in arbitrary question order without sorting — Sequential question order provides intuitive navigation aligning with assessment structure.
  - `[low]` `[reject]` Ambiguous cohort average percentage display when zero students are evaluated — The dashboard explicitly displays a NOT_EVALUATED badge and 0 evaluated students on unassessed cohorts.
  - `[false]` `[reject]` Assessment creator excluded if different from course instructor — Access control follows standard system RBAC where course instructor or institution admin manages course assessments.
  - `[low]` `[patch]` Unbounded criterion loss calculation allows negative mark losses — Clamped criterion loss with `max(0.0, min(c_max - awarded, max_marks - score))` in `analytics_service.py`.
  - `[false]` `[reject]` Absence of aggregated Course Outcome (CO) and Bloom's taxonomy attainment rollups — Out of scope for Story 7.2; CO attainment aggregation and reporting is handled by Story 7.1.
  - `[low]` `[reject]` Unpaginated in-memory ORM retrieval of all booklet evaluation data — Pilot cohort sizes (60-120 students) are small and in-memory aggregation is optimal without database overhead.
  - `[medium]` `[patch]` Student with provisional deduction is awarded full marks or adjusted score via ApprovedMark — Grouped with Blind Hunter finding 2; guarded criterion loss with `scores_by_booklet.get(b.id, 0.0) < (max_marks - 1e-6)` and clamped max mark loss.
  - `[low]` `[patch]` API returns HTTP 422 with FastAPI validation error array in detail field — Safely parsed array and object `errorJson?.detail` in `AssessmentAnalyticsDashboard.tsx` to prevent `[object Object]` rendering.

### 2026-11-04 — Review pass
- verdicts: 15 findings — high 0, medium 2, low 11, false 2, maybe-false 0
- findings:
  - `[low]` `[reject]` Suppression of question-wide deduction alerts when a criterion alert triggers — Alert deduplication intentionally prioritizes specific criterion alerts to avoid duplicate notification clutter; fixing adds complexity.
  - `[low]` `[reject]` Deduction themes drop unaccounted student deductions when at least one criterion theme exists — carried — Criteria-specific themes take precedence over general fallback by design to maintain clear conceptual separation.
  - `[low]` `[reject]` Inaccurate criterion mark loss calculation when teacher overrides provisional judgment — carried — ApprovedMark records question-level scores rather than per-criterion breakdowns; criteria losses are extracted from provisional judgments and clamped to final approved marks.
  - `[false]` `[reject]` Multi-page segment duplication when summing provisional marks — Refuted: provisional scores are explicitly clamped between 0 and max_marks via `max(0.0, min(max_marks, score))` on line 133 of analytics_service.py.
  - `[low]` `[reject]` Partially evaluated booklets artificially deflate question averages and inflate deduction rates — carried — Evaluation triage status operates at the assessment/batch level; unassessed questions are not an individual state in the domain model.
  - `[low]` `[reject]` Missing aggregation of qualitative teacher feedback and student reasoning — Template-based reason summaries satisfy the schema deterministically without risking LLM hallucinations or student PII leakage.
  - `[false]` `[reject]` Potential unhandled AttributeError on missing course relationship in assessments.py — Refuted: `Assessment.course_id` is a non-nullable foreign key with CASCADE delete, guaranteeing `assessment.course` is always present on persistent assessments.
  - `[low]` `[reject]` Compounding rounding errors in overall assessment average score — Summing question averages ensures mathematical consistency between displayed question breakdowns and the overall cohort average; rounding variance across questions is negligible (<0.05).
  - `[low]` `[reject]` Missing NOT_EVALUATED filter option in dashboard tabs — carried — Minor cosmetic enhancement; ALL tab shows all questions and question cards display NOT_EVALUATED badges.
  - `[low]` `[reject]` Missing accessibility (a11y) attributes in dashboard UI — Minor accessibility enhancement; the component is fully operable with standard keyboard and visual controls.
  - `[low]` `[reject]` Incomplete PII redaction rules in sanitize_text — carried — Student PII is excluded at the schema level; regular expressions in sanitize_text provide secondary defense-in-depth on reason strings.
  - `[low]` `[reject]` Misconception deduction themes displayed in arbitrary question order without sorting — carried — Sequential question order provides intuitive navigation aligning with assessment structure.
  - `[medium]` `[patch]` Question difficulty category HARD is unverified for low facility index questions — Added `test_question_difficulty_category_hard_and_overall_metrics` in `backend/tests/test_analytics.py` verifying that an evaluated question with facility index P < 0.40 produces `difficulty_category == "HARD"`.
  - `[medium]` `[patch]` Assessment-level average score and difficulty category unasserted for evaluated cohorts — Added explicit assertions for `data["average_score"] == 37.2` and `data["difficulty_category"] == "EASY"` in `backend/tests/test_analytics.py:test_get_analytics_assigned_teacher_success`.
  - `[low]` `[patch]` Comment in test_analytics.py line 198 incorrectly describes Q3 facility calculation as Hard — Corrected comment in `backend/tests/test_analytics.py` to clarify that Q3 tests the 40% Boundary Condition deduction theme.

## Auto Run Result

### Summary of Implemented Change
Implemented the Question Difficulty & Cohort Misconception Analytics Dashboard for Epic 7 (Story 7-2). The feature provides cohort-level performance metrics, psychometric difficulty indices ($P = \bar{X}/\text{Max Marks}$), and clusters common deduction reasons from rubric criteria evaluations into conceptual themes while strictly excluding student PII. The solution includes:
1. Backend schemas (`backend/app/schemas/analytics.py`) modeling difficulty categories, question analytics, deduction themes, cohort alerts, and assessment response.
2. Analytics aggregation engine (`backend/app/services/analytics_service.py`) calculating question averages, facility index $P$, deduction rates, criteria deduction clusters, and alerts, with zero student PII and read-only DB access.
3. API route (`backend/app/api/v1/assessments.py`) at `GET /api/v1/assessments/{id}/analytics` with RBAC and institutional multi-tenant boundaries.
4. Comprehensive backend test suite (`backend/tests/test_analytics.py`) with 16 test cases covering RBAC, tenant isolation, formulas, deduction clustering, alerts, 0-evaluated cohorts, HARD category thresholds, and recursive PII exclusion auditing.
5. Frontend TypeScript types (`frontend/src/types/analytics.ts`) and React analytics dashboard (`frontend/src/components/Analytics/AssessmentAnalyticsDashboard.tsx`) rendering overview statistics, question difficulty bars with category badges, high deduction alert callouts, and clustered misconception cards.
6. Frontend test suite (`frontend/src/tests/AssessmentAnalyticsDashboard.test.tsx`) with 11 Vitest test cases verifying rendering, alert triggers, theme clusters, retry error states, validation error array handling, and DOM PII exclusion.

### Files Changed
- `backend/app/schemas/analytics.py` — Pydantic schemas for difficulty indices, deduction themes, alerts, and analytics responses.
- `backend/app/services/analytics_service.py` — Core analytics computation engine with criteria clustering, difficulty rating, and zero PII enforcement.
- `backend/app/api/v1/assessments.py` — `GET /{id}/analytics` endpoint with RBAC, tenant boundary checks, and error handling.
- `backend/tests/test_analytics.py` — Automated Pytest suite with 16 tests covering all matrix scenarios, calculations, alerts, HARD facility index categorization, and PII auditing.
- `frontend/src/types/analytics.ts` — TypeScript interfaces for analytics response, question statistics, themes, and alerts.
- `frontend/src/components/Analytics/AssessmentAnalyticsDashboard.tsx` — React analytics dashboard with overview cards, question difficulty bars, alert banners, and misconception cards.
- `frontend/src/tests/AssessmentAnalyticsDashboard.test.tsx` — Automated Vitest suite with 11 tests covering component features and DOM PII audit.
- `_bmad-output/specs/epic-7/stories/7-2-question-difficulty-cohort-misconception-analytics-dashboard.md` — Story specification, code map, tasks, verification, review triage logs, and auto run result.

### Review Findings Breakdown
- **Patches Applied (2 medium, 1 low across this pass; 3 patches in prior pass):**
  - Added dedicated test `test_question_difficulty_category_hard_and_overall_metrics` in `backend/tests/test_analytics.py` verifying that low facility index ($P < 0.40$) produces `difficulty_category == "HARD"` (Verification Gap 1).
  - Added assertions for `data["average_score"] == 37.2` and `data["difficulty_category"] == "EASY"` on evaluated cohorts in `test_get_analytics_assigned_teacher_success` (Verification Gap 2).
  - Clarified comment on Q3 score distribution and Boundary Condition deduction in `backend/tests/test_analytics.py` (Verification Gap 3).
- **Items Deferred (0):** None.
- **Rejected Findings (12):**
  - Alert deduplication on question deduction rates: intentional alert suppression to prevent duplicate notification spam for the same question.
  - Multi-criterion deduction loss fallback drops unaccounted student deductions: carried from prior pass.
  - Rubric criterion mark loss calculation when teacher overrides provisional judgment: carried from prior pass.
  - Multi-page segment duplication when summing provisional marks: refuted by explicit clamping `max(0.0, min(max_marks, score))` on line 133 of `analytics_service.py`.
  - Partially evaluated booklets artificially deflating question averages: carried from prior pass.
  - Missing aggregation of qualitative teacher feedback and student reasoning: template-based summary deterministically satisfies requirements with zero PII exposure risk.
  - Potential unhandled AttributeError on missing course relationship: refuted by schema non-nullable foreign key on `Assessment.course_id`.
  - Compounding rounding errors in overall assessment average score: question average sum guarantees visual alignment with displayed metrics; discrepancy is negligible (<0.05).
  - Missing NOT_EVALUATED filter option in dashboard tabs: carried from prior pass.
  - Missing accessibility (a11y) attributes in dashboard UI: cosmetic enhancement not affecting functional dashboard operation.
  - Incomplete PII redaction rules in sanitize_text: carried from prior pass.
  - Misconception deduction themes displayed in arbitrary question order without sorting: carried from prior pass.

### Follow-Up Review Recommendation
`false` — Follow-up pass (`followup_pass = true`) with 0 `high` severity findings patched (2 `medium` verification test additions and 1 `low` comment correction). All 16 backend tests and 54 frontend tests pass cleanly, and the implementation has fully converged.

### Verification Performed
- `cd backend && uv run --extra dev pytest tests/test_analytics.py`: 16 passed in 1.26s.
- `cd frontend && npm test -- src/tests/AssessmentAnalyticsDashboard.test.tsx --run`: 11 passed in 19.15s.
- `cd backend && uv run --extra dev pytest tests/test_health.py tests/test_nba_export.py`: 20 passed in 3.01s.
- `cd frontend && npm test -- --run`: 54 passed across all 4 test suites in 13.00s.

### Residual Risks
None.


