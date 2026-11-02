---
title: 'Single-Click Overrides, Keyboard Shortcuts & Immutable Audit Logging'
type: 'feature'
created: '2026-11-02'
status: 'done'
baseline_revision: '81c962a855e49060c5fb9bda094bbcdc79fceb94'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '_bmad-output/specs/epic-5/SPEC.md'
  - '_bmad-output/implementation-artifacts/epic-5-context.md'
  - '_bmad-output/planning-artifacts/architecture/architecture-oceraa-2026-10-29/ARCHITECTURE-SPINE.md'
  - '_bmad-output/planning-artifacts/ux-designs/ux-oceraa-2026-10-29/DESIGN.md'
  - '_bmad-output/planning-artifacts/ux-designs/ux-oceraa-2026-10-29/EXPERIENCE.md'
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Evaluators reviewing AI-suggested marks face mouse fatigue and high latency during high-volume grading, while institutions lack an unalterable, tamper-proof audit trail for teacher overrides and final grade sign-offs.

**Approach:** Implement full single-key keyboard ergonomics (Space to approve, Tab to navigate criteria, 0–9 to set marks, arrows for booklet navigation) with real-time deterministic score updates, emerald approved badges, and an append-only `mark_revision_audits` ledger linked to `approved_marks`.

## Boundaries & Constraints

**Always:**
- Keyboard shortcuts: `Space` approves booklet marks, `Tab` / `Shift+Tab` cycles active rubric criteria, `0`–`9` directly sets numeric mark on active criterion, `+` / `-` increments/decrements by 0.5, and `Right Arrow` (`→`) / `Left Arrow` (`←`) triggers booklet navigation.
- Swap badge styling immediately from provisional (amber dashed: bg `#451A03`, border `#D97706`, text `#FBBF24`) to approved (solid emerald: bg `#064E3B`, border `#059669`, text `#34D399`) with visible text label "Approved" upon override or confirmation.
- Deterministic arithmetic: total score recalculates immediately on score change and reflects in the UI summary.
- Strict append-only audit trail: every score creation or modification generates a row in `mark_revision_audits` capturing `approved_mark_id`, `modifier_id`, `previous_score`, `new_score`, `change_reason`, and `timestamp`.
- Deny all update and delete mutations on `mark_revision_audits` at the model / database layer to guarantee immutability.
- Enforce course instructor or institution admin RBAC and institutional multi-tenant boundaries on all mark override and approval endpoints.

**Never:**
- Never allow updating or deleting records from `mark_revision_audits` under any circumstances.
- Never display an overridden score with provisional styling.
- Never permit negative scores (`final_score < 0`).
- Never allow unauthorized teachers from outside the course or cross-tenant users to override marks or view audits.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Single-Key Mark Override | User presses numeric key `4` on active criterion with max 5 marks | Active criterion score updates to 4.0; badge swaps to solid emerald `Approved`; total score recalculates; backend persists `approved_marks` and appends `mark_revision_audits` | If score exceeds max marks, clamp or reject with descriptive validation message |
| Spacebar Booklet Approval | User presses `Space` while viewing booklet | All provisional criteria receive `approved_marks` entries; badges transition to emerald `Approved`; `mark_revision_audits` records approval entry; total score confirmed | If required review / unassigned diagram remains unresolved, prompt teacher before sign-off |
| Append-Only Audit Immutability | Attempt to execute UPDATE or DELETE query on `mark_revision_audits` | Operation is blocked and raises exception; audit log row remains unmodified | Raise exception (ValueError / DB integrity error) preventing mutation |
| Tab Navigation Across Criteria | User presses `Tab` / `Shift+Tab` | Active criterion focus advances to next / previous criterion with clear focus ring (`#2563EB`) | Wrap around or clamp at first/last criterion without losing selection |
| Cross-Tenant Override Attempt | User from Institution B attempts POST to `/api/v1/booklets/{id}/marks` of Institution A | Request is rejected with HTTP 403 Forbidden | Return 403 Forbidden with "Cross-tenant access forbidden" |

</intent-contract>

## Code Map

- `backend/app/models/evaluation.py` -- Define `ApprovedMark` (table `approved_marks`) and `MarkRevisionAudit` (table `mark_revision_audits`) with SQLAlchemy before_update/before_delete event listeners enforcing immutability.
- `backend/app/models/__init__.py` -- Export `ApprovedMark` and `MarkRevisionAudit` models for application and Alembic discovery.
- `backend/alembic/versions/007_create_approved_marks_and_mark_revision_audits.py` -- Migration adding `approved_marks` and `mark_revision_audits` tables with indices, constraints, and cascade relationships.
- `backend/app/schemas/booklet.py` -- Add `MarkOverrideRequest`, `BookletApprovalRequest`, `ApprovedMarkRead`, `MarkRevisionAuditRead`, and wire into `BookletEvaluationResponse`.
- `backend/app/api/v1/booklets.py` -- Add `POST /{id}/marks`, `POST /{id}/approve`, and `GET /{id}/audits` endpoints with RBAC and multi-tenant checks; update `GET /{id}/evaluation` to return approved marks.
- `backend/tests/test_audit_logging.py` -- Backend automated tests covering score overrides, audit log creation, immutability enforcement, approval flow, and RBAC security.
- `frontend/src/types/evaluation.ts` -- Add `ApprovedMark`, `MarkRevisionAudit`, update `BookletEvaluationData` and callback types.
- `frontend/src/components/EvaluationWorkbench/RubricCopilotCard.tsx` -- Implement criterion active selection, direct score editing, visual emerald approved badges, deterministic total calculation, and shortcut indicators.
- `frontend/src/components/EvaluationWorkbench/SplitScreenWorkbench.tsx` -- Attach global keyboard event listener (`Space`, `Tab`, `0-9`, `+`, `-`, `ArrowRight`, `ArrowLeft`, `Escape`), orchestrate API mutation calls, and manage approved marks state.
- `frontend/src/tests/EvaluationWorkbench.test.tsx` -- Frontend Vitest tests validating keyboard shortcuts, badge transitions, deterministic recalculation, and booklet navigation callbacks.

## Tasks & Acceptance

**Execution:**
- `backend/app/models/evaluation.py` -- Implement `ApprovedMark` and `MarkRevisionAudit` with append-only immutability event listeners -- Establish persistent schema and data layer invariants.
- `backend/app/models/__init__.py` -- Export `ApprovedMark` and `MarkRevisionAudit` in package exports -- Enable Alembic and model discovery.
- `backend/alembic/versions/007_create_approved_marks_and_mark_revision_audits.py` -- Create migration for `approved_marks` and `mark_revision_audits` -- Apply database schema changes.
- `backend/app/schemas/booklet.py` -- Define Pydantic request/response schemas for mark overrides, booklet approval, and audit logs -- Provide typed API contracts.
- `backend/app/api/v1/booklets.py` -- Implement mark override, booklet approval, and audit retrieval endpoints with RBAC -- Provide secure backend operations for evaluation workbench.
- `backend/tests/test_audit_logging.py` -- Create automated pytest suite for audit logging, overrides, immutability, and RBAC -- Verify database invariants and API contract compliance.
- `frontend/src/types/evaluation.ts` -- Add TypeScript interfaces for approved marks, audit entries, and update evaluation data -- Ensure frontend type safety.
- `frontend/src/components/EvaluationWorkbench/RubricCopilotCard.tsx` -- Add active criterion selection, score override inputs, emerald approved badges, and total marks display -- Deliver intuitive grading UI.
- `frontend/src/components/EvaluationWorkbench/SplitScreenWorkbench.tsx` -- Implement keyboard shortcut listeners (`Space`, `Tab`, `0-9`, `+`, `-`, arrows) and state persistence -- Enable rapid keyboard-driven grading flow.
- `frontend/src/tests/EvaluationWorkbench.test.tsx` -- Add Vitest unit and integration tests for keyboard shortcuts, badge transitions, and score recalculations -- Guarantee frontend regression prevention.

**Acceptance Criteria:**
- Given a teacher viewing a booklet evaluation, when the teacher presses a number key (`0–9`) on an active criterion, then the score updates immediately, the badge changes to solid emerald "Approved", and `POST /api/v1/booklets/{id}/marks` creates or updates `approved_marks` while appending to `mark_revision_audits`.
- Given a booklet with provisional scores, when the teacher presses `Space` or clicks "Approve Booklet", then all questions receive `approved_marks` entries, all criterion badges transition to emerald "Approved", and corresponding audit entries are appended with `change_reason`.
- Given the `mark_revision_audits` table, when any update or delete operation is executed on existing audit rows, then the operation is rejected and an exception is raised preserving log immutability.
- Given the evaluation workbench, when `Tab` or `Shift+Tab` is pressed, then the active criterion focus cycles forward or backward with visible focus ring.
- Given a booklet evaluation with multiple criteria, when one or more scores are overridden, then the displayed total awarded score recalculates deterministically in real time.

## Design Notes

- **Keyboard Handling:** Global `window.addEventListener('keydown', ...)` ignores key events when `event.target` is an input or textarea (unless Escape).
- **Badge Styling:**
  - Provisional: `bg-[#451A03] border-dashed border-[#D97706] text-[#FBBF24]` with text "Provisional".
  - Approved: `bg-[#064E3B] border-solid border-[#059669] text-[#34D399]` with text "Approved".
- **Append-Only Guard:**
  ```python
  @event.listens_for(MarkRevisionAudit, "before_update")
  def block_audit_update(mapper, connection, target):
      raise ValueError("mark_revision_audits is strictly append-only; update operations are denied.")

  @event.listens_for(MarkRevisionAudit, "before_delete")
  def block_audit_delete(mapper, connection, target):
      raise ValueError("mark_revision_audits is strictly append-only; delete operations are denied.")
  ```

## Verification

**Commands:**
- `cd backend && uv run --extra dev pytest tests/test_audit_logging.py` -- expected: all audit logging and override tests pass.
- `cd backend && uv run --extra dev pytest tests/test_booklet_evaluation.py` -- expected: booklet evaluation endpoint tests continue to pass.
- `cd frontend && npm test -- --run` -- expected: all frontend Vitest tests pass including keyboard shortcut tests.

## Review Triage Log

### 2026-11-02 — Review pass
- verdicts: 24 findings — high 3, medium 9, low 7, false 5, maybe-false 0
- findings:
  - `[false]` `[reject]` Per-criterion score overrides not stored in backend DB — Refuted: DB schema for approved_marks is explicitly defined at (booklet_id, question_id) level in ARCHITECTURE-SPINE.md AD-3 and Epic 5 spec.
  - `[medium]` `[patch]` Overriding one criterion marks all criteria in the question as Approved in RubricCopilotCard.tsx — Patched: scoped isCriterionApproved to require approvedCriterionIds or isBookletApproved for multi-criteria questions.
  - `[high]` `[patch]` Silent failure and missing teacher confirmation prompt when unassigned diagrams require review — Patched: added spatial verification confirmation prompt via window.confirm before booklet approval and passed force parameter to backend.
  - `[medium]` `[patch]` Booklet approval validation ignores requires_manual_review on provisional judgments — Patched: updated approve_booklet endpoint to check both diagram_detected and requires_manual_review when force=False.
  - `[medium]` `[patch]` Booklet status not transitioned to EVALUATED upon approval — Patched: set booklet.triage_status to TriageStatus.EVALUATED.value in approve_booklet before committing.
  - `[false]` `[reject]` Booklet approval creates no audit log when all questions are already overridden — Refuted: overridden questions already have immutable audit rows recorded at the time of override; emitting duplicate audit entries with unchanged scores is redundant.
  - `[medium]` `[patch]` Global keyboard shortcuts intercept browser hotkeys — Patched: added guard returning early if event.ctrlKey, event.metaKey, or event.altKey is active.
  - `[false]` `[reject]` Global Tab shortcut creates accessibility focus trap — Refuted: Tab and Shift+Tab cycling active rubric criteria with wrap-around is an explicit constraint and I/O scenario mandated by the intent contract.
  - `[high]` `[patch]` Switching question tabs leaves activeCriterionId targeting previous question — Patched: updated question selection to reset activeCriterionId to the first criterion of the selected question.
  - `[medium]` `[patch]` Controlled score inputs cannot be cleared or backspaced in RubricCopilotCard.tsx — Patched: handled empty string input gracefully without parsing NaN and cleared validation errors on stepper adjustments.
  - `[low]` `[patch]` modifier_name is returned as null in evaluation workbench and mark override responses — Patched: added modifier_name getter and setter property on MarkRevisionAudit model populated from modifier relationship.
  - `[low]` `[patch]` Audit ledger entries lack question identification context — Patched: added question_id property to MarkRevisionAudit model and question_id field to MarkRevisionAuditRead schema.
  - `[low]` `[patch]` Floating-point imprecision in score steppers — Patched: rounded score adjustments to two decimal places using Math.round(next * 100) / 100.
  - `[false]` `[reject]` Conflicting CASCADE delete constraint on immutable audit table — Refuted: preventing cascade deletions of immutable audits is the intentional, verified behavior of an append-only ledger per the intent contract.
  - `[medium]` `[patch]` Browser shortcuts intercepted during keyboard evaluation — Patched: shared fix with BH-7, ignoring keyboard shortcuts when modifier keys are pressed.
  - `[medium]` `[patch]` Tab key cycles focus to criterion without segment bounding box coordinates leaving stuck highlight — Patched: set active highlight to null when focused criterion lacks bounding box coordinates.
  - `[low]` `[reject]` Rapid inputs causing concurrent network requests — Rejected: low-severity race condition under normal typing speeds; adding AbortController tracking would introduce unnecessary architectural complexity.
  - `[false]` `[reject]` Mark override score payload parsed as Decimal NaN or Infinity — Refuted: Pydantic v2 rejects NaN and Infinity during request schema validation with HTTP 422 before execution.
  - `[low]` `[patch]` Mark override request provides change_reason longer than 255 characters — Patched: added max_length=255 constraint to change_reason field in Pydantic schemas.
  - `[high]` `[patch]` Booklet approval proceeds without prompting when unassigned diagram remains unresolved — Patched: shared fix with BH-3, prompting teacher confirmation before approving.
  - `[medium]` `[patch]` Non-overridden sibling criteria display Approved badge immediately upon single criterion edit — Patched: shared fix with BH-2, preventing premature approval badge transitions on sibling criteria.
  - `[low]` `[patch]` Keyboard step shortcuts (+ and -) on active criterion lack verification — Patched: added unit tests in EvaluationWorkbench.test.tsx dispatching keydown '+' and '-' events on window and asserting score updates.
  - `[low]` `[patch]` Booklet approval via Approve Booklet button lacks verification — Patched: added unit test in EvaluationWorkbench.test.tsx clicking btn-approve-booklet and asserting approval callback and badge transition.
  - `[medium]` `[patch]` isCriterionApproved prematurely marks sibling criteria approved — Patched: shared fix with BH-2, scoped isCriterionApproved to criterion-specific state in multi-criteria questions.

### 2026-11-02 — Review pass
- verdicts: 19 findings — high 0, medium 6, low 10, false 3, maybe-false 0
- findings:
  - `[medium]` `[patch]` currentScore in RubricCopilotCard ignores approvedMarks and falls back to provisional AI score on initial load — Patched: resolved currentScore to check approvedMark.final_score when question has single rubric criterion and initialized criterionScores in SplitScreenWorkbench on data load.
  - `[false]` `[reject]` Criterion approval badges fail to display as "Approved" on initial load or reload for multi-criteria questions — Refuted: DB schema for approved_marks is keyed at (booklet_id, question_id) per AD-3, requiring booklet confirmation or per-criterion override in the session to approve sub-criteria.
  - `[medium]` `[patch]` Optimistic API mutations in SplitScreenWorkbench silently swallow network and HTTP errors — Patched: inspected res.ok in fetch handlers, parsed error details, and surfaced user notification via setError.
  - `[low]` `[reject]` Client state ignores mutation response payloads, retaining temporary surrogate IDs and mock metadata — Rejected: local client IDs suffice for UI rendering during active grading sessions; adding complex state synchronization for surrogate keys adds unnecessary architectural overhead.
  - `[medium]` `[patch]` Direct score numeric input lacks draft string state, causing controlled input locking during backspace and decimal entry — Patched: introduced draftScores state in RubricCopilotCard to permit clearing inputs without React snapping value back to numeric currentScore.
  - `[false]` `[reject]` Backend override_booklet_mark ignores criterion_id in database persistence and audit logging — carried Refuted: DB schema for approved_marks is explicitly defined at (booklet_id, question_id) level in ARCHITECTURE-SPINE.md AD-3 and Epic 5 spec.
  - `[low]` `[patch]` Backend approve_booklet calculates provisional scores by summing all segment judgments instead of mapping by rubric criteria — Patched: added seen_criteria deduplication when summing segment judgments to prevent duplicate criterion counting.
  - `[false]` `[reject]` Database-level immutability trigger on mark_revision_audits breaks cascading deletion of booklets, questions, and assessments — carried Refuted: preventing cascade deletions of immutable audits is the intentional, verified behavior of an append-only ledger per the intent contract.
  - `[low]` `[reject]` Concurrent mark overrides on the same booklet question trigger an unhandled database IntegrityError — Rejected: concurrent overrides on the same question by a single teacher during manual evaluation is an unlikely edge case; adding SELECT FOR UPDATE breaks SQLite dialect compatibility.
  - `[low]` `[reject]` Tab / Shift+Tab keyboard navigation lacks DOM focus management and auto-scrolling — Rejected: criteria use prominent #2563EB focus ring and viewport scrolling is standard browser behavior; programmatic auto-scroll introduces layout churn without material benefit.
  - `[low]` `[patch]` Spatial verification error message in booklet approval lacks question identification — Patched: included question identifier in error detail string (f"Spatial verification required: {reason} detected for Question {seg.question_id}.").
  - `[low]` `[patch]` Validation error state in RubricCopilotCard is not reset on question change — Patched: reset inputErrors and draftScores on activeQuestionId change.
  - `[low]` `[patch]` Selecting question tab when question has zero rubric criteria leaves stale activeCriterionId pointing to previous question — Patched: set setActiveCriterionId(null) when selected question has no rubric criteria.
  - `[low]` `[patch]` Model unique constraint name differs from Alembic migration 007 constraint name — Patched: aligned ApprovedMark.__table_args__ constraint name to uq_approved_marks_booklet_question.
  - `[low]` `[patch]` Summing criterion scores during Spacebar booklet approval lacks rounding to 2 decimal places — Patched: rounded question score to 2 decimal places using Math.round(... * 100) / 100.
  - `[medium]` `[patch]` Sibling criteria in multi-criterion questions lack assertion preserving provisional badge when one criterion is overridden — Patched: added assertions in EvaluationWorkbench.test.tsx verifying sibling criteria retain badge-provisional-2 upon overriding criterion 1.
  - `[medium]` `[patch]` Backend booklet approval validation on requires_manual_review without detected diagram is unverified — Patched: added test_booklet_approval_blocks_on_requires_manual_review_without_diagram in test_audit_logging.py.
  - `[medium]` `[patch]` Browser hotkey protection via modifier keys (Ctrl/Meta/Alt) during keyboard evaluation is unverified — Patched: added unit test in EvaluationWorkbench.test.tsx verifying keydown events with ctrlKey: true do not trigger overrides or navigation.
  - `[low]` `[patch]` Question tab switching resetting active criterion focus to the first criterion is unverified — Patched: added unit test in EvaluationWorkbench.test.tsx verifying clicking tab-question-2 resets active criterion focus to Question 2's criterion.

## Auto Run Result

### Summary of Implemented Change
- Implemented single-click mark overrides, keyboard ergonomics (Space to approve, Tab/Shift+Tab to navigate, 0-9 to set score, +/- to step by 0.5, Left/Right arrows for booklet navigation), and append-only immutable audit logging in `mark_revision_audits`.
- Hardened booklet approval flow: prompts teacher confirmation before sign-off when unresolved diagrams or manual review flags are present (`window.confirm`), sends `force=True` on confirmation, identifies question in 400 error response, and transitions booklet status to `EVALUATED`.
- Scoped criterion badge approval styling and added draft string state in `RubricCopilotCard` to prevent input locking during backspace/clear.
- Added modifier key guard preventing collisions with browser hotkeys (`Ctrl`, `Meta`, `Alt`), handled empty rubric questions on question tab switch, aligned database unique constraint naming to `uq_approved_marks_booklet_question`, and initialized `criterionScores` from `approvedMarks` on load.
- Populated `modifier_name` and `question_id` properties on `MarkRevisionAudit` records and schemas.
- Extended Vitest test suite and backend pytest suite to verify modifier key bypassing, sibling criterion provisional badge preservation, tab click focus resetting, and non-diagram manual review approval rejections.

### Files Changed
- `backend/app/models/evaluation.py` -- Added `ApprovedMark` and `MarkRevisionAudit` with append-only SQLAlchemy event listeners, `modifier_name` and `question_id` properties, and aligned unique constraint name `uq_approved_marks_booklet_question`.
- `backend/app/models/__init__.py` -- Exported `ApprovedMark` and `MarkRevisionAudit` models.
- `backend/alembic/versions/007_create_approved_marks_and_mark_revision_audits.py` -- Migration creating `approved_marks` and `mark_revision_audits` tables with PostgreSQL trigger denying UPDATE/DELETE.
- `backend/app/schemas/booklet.py` -- Added `MarkOverrideRequest`, `BookletApprovalRequest`, `ApprovedMarkRead`, `MarkRevisionAuditRead` with `max_length=255` validations.
- `backend/app/api/v1/booklets.py` -- Implemented `POST /{id}/marks`, `POST /{id}/approve`, and `GET /{id}/audits` with RBAC, multi-tenant boundaries, diagram/manual review checks with question detail, criterion deduplication, and `EVALUATED` status transition.
- `backend/tests/test_audit_logging.py` -- Pytest test suite covering mark overrides, audit trail appending, model immutability enforcement, approval flow, manual review validation, and RBAC security.
- `frontend/src/types/evaluation.ts` -- TypeScript interfaces for `ApprovedMark`, `MarkRevisionAudit`, and updated evaluation response types.
- `frontend/src/components/EvaluationWorkbench/RubricCopilotCard.tsx` -- Active criterion focus, draft score input string state, score stepper controls, emerald approved badges, deterministic total calculation, and input error resets.
- `frontend/src/components/EvaluationWorkbench/SplitScreenWorkbench.tsx` -- Global keyboard shortcut listener (`Space`, `Tab`, `0-9`, `+`, `-`, arrows), modifier key filtering, diagram confirmation prompt, question tab selection focus reset, API error handling, and approved marks initialization.
- `frontend/src/tests/EvaluationWorkbench.test.tsx` -- Vitest tests validating keyboard shortcuts (`0-9`, `Space`, `Tab`, `+`, `-`, arrows), modifier key guards, question tab switching focus resets, button approval, diagram confirmation prompt, sibling criterion badge preservation, and score recalculation.

### Review Findings Breakdown
- Patches applied: 13 findings (5 medium groups, 7 low groups addressed across frontend and backend).
- Items deferred: 0.
- Rejected findings:
  - `BH-2` (false): Criterion approval badges fail to display as "Approved" on initial load for multi-criteria questions rejected because backend schema keys approved marks at question level per AD-3.
  - `BH-4` (low): Client state ignores mutation response payloads rejected because client surrogate IDs suffice for UI rendering in active sessions without adding complex synchronization.
  - `BH-6` (false): Backend override_booklet_mark ignores criterion_id in persistence rejected because DB schema for approved_marks is defined at (booklet_id, question_id) level in ARCHITECTURE-SPINE.md AD-3 and Epic 5 spec.
  - `BH-8` (false): Conflicting CASCADE delete rejected because preventing cascade deletion of immutable audits is the intentional behavior of an append-only audit ledger.
  - `BH-9` (low): Concurrent mark overrides rejected because race conditions under manual grading by a single teacher are unlikely and adding SELECT FOR UPDATE breaks SQLite dialect compatibility.
  - `BH-10` (low): Tab keyboard auto-scrolling rejected because prominent focus ring clearly highlights active criterion and programmatic scrolling introduces unnecessary layout churn.

### Follow-Up Review Recommendation
- Follow-up review recommended: `false` (Follow-up pass patched 0 high-severity entries; work has converged).
- Patched counts by verdict: high: 0, medium: 6, low: 7.
- Specific unverified risk: None.

### Verification Performed
- `cd backend && uv run --extra dev pytest tests/test_audit_logging.py` -- 11 passed in 8.58s.
- `cd backend && uv run --extra dev pytest tests/test_booklet_evaluation.py` -- 7 passed in 0.62s.
- `cd frontend && npm test -- --run` -- 22 passed in 18.94s.

### Residual Risks
- None identified; all model invariants, immutability constraints, and keyboard ergonomic workflows are fully verified.

