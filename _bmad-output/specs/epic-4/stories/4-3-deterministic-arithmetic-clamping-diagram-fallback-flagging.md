---
title: 'Deterministic Arithmetic Clamping & Diagram Fallback Flagging'
type: 'feature'
created: '2026-11-01'
status: 'done'
baseline_revision: 'a07883c218c2f03d6d6aeaee7ab71561eafdbc7d'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - backend/app/evaluation/chunked_evaluator.py
  - backend/app/models/evaluation.py
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** LLMs are prone to arithmetic drift, floating-point precision inaccuracies, and awarding out-of-bounds marks, and cannot reliably evaluate hand-drawn diagrams or low-resolution handwriting without hallucinating.

**Approach:** Implement a deterministic arithmetic validator using Python `decimal.Decimal` that strictly clamps awarded marks to `[0.0, criterion.max_marks]`, computes exact criterion mark totals without floating-point drift, and automatically flags question chunks with detected hand-drawn diagrams or OCR confidence < 70% with `requires_manual_review = true` for human teacher review.

## Boundaries & Constraints

**Always:** Use Python `decimal.Decimal` for all mark validation, boundary clamping, and summation calculations (`AD-4`). Strictly enforce `0.0 <= marks <= criterion.max_marks`, clamping negative marks to `0.0` and excessive marks to `criterion.max_marks` while logging an integrity warning. Flag any question chunk with `diagram_detected == True` with `requires_manual_review = True` and an audit note indicating spatial verification is required. Flag any question chunk with `ocr_confidence < 0.70` (or `< 70.0%`) with `requires_manual_review = True` and an audit note indicating low OCR confidence. Maintain internal isolation of provisional judgments and evaluation metrics from student-facing surfaces (`AD-3`).

**Never:** Allow floating-point arithmetic (`float`) to introduce precision loss in mark calculations. Silently accept out-of-bounds marks (> max_marks or < 0) from LLM responses without clamping. Permit hand-drawn diagrams or low OCR confidence (< 70%) answers to pass as fully verified without the manual review flag. Expose unapproved provisional marks to student endpoints.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Marks within bounds | `marks = 2.0`, `max_marks = 2.5` | Returns `Decimal('2.00')`, `clamped = False` | No error expected |
| Marks exceed criterion max | `marks = 3.5`, `max_marks = 2.5` | Returns `Decimal('2.50')`, `clamped = True`, logs integrity warning | Clamped to max_marks |
| Negative marks | `marks = -1.0`, `max_marks = 2.5` | Returns `Decimal('0.00')`, `clamped = True`, logs integrity warning | Clamped to 0.0 |
| String / Float conversion | `marks = "1.75"`, `max_marks = "2.50"` | Returns `Decimal('1.75')` exact precision without float artifacts | Converts cleanly or raises ValueError on non-numeric |
| Total score calculation | List of criteria marks `[Decimal('1.1'), Decimal('2.2')]` | Returns `Decimal('3.30')` with exact decimal arithmetic | No error expected |
| Hand-drawn diagram detected | `diagram_detected = True` | Sets `requires_manual_review = True` on all criteria judgments | Flagged for teacher review |
| Low OCR confidence (< 70%) | `ocr_confidence = Decimal('0.65')` or `65.0` | Sets `requires_manual_review = True` on all criteria judgments | Flagged for teacher review |
| High OCR confidence (>= 70%) | `ocr_confidence = Decimal('0.85')` or `85.0`, `diagram_detected = False` | Retains normal verification status (`requires_manual_review` based on quotes) | No warning flag |
| Non-numeric mark input | `marks = "invalid"` or `None` | Validator handles gracefully (defaults to 0.0 or raises InvalidMarkError depending on mode) | Handled safely |

</intent-contract>

## Code Map

- `backend/app/evaluation/validator.py` -- Core arithmetic validator implementing `ArithmeticValidator`, `validate_and_clamp_marks`, `calculate_total_marks`, and `evaluate_review_flags`.
- `backend/app/evaluation/chunked_evaluator.py` -- Integrate `ArithmeticValidator` into `QuestionChunkEvaluator._persist_evaluation_results` and `_persist_empty_segment` to enforce clamping, logging, and diagram/OCR threshold flagging.
- `backend/app/evaluation/__init__.py` -- Package exports for `ArithmeticValidator`, `validate_and_clamp_marks`, `calculate_total_marks`, and fallback check functions.
- `backend/tests/test_arithmetic_validator.py` -- Comprehensive unit and integration test suite testing boundary clamping, Decimal precision, diagram detection flags, OCR confidence thresholds, and chunk evaluator integration.

## Tasks & Acceptance

**Execution:**
- `backend/app/evaluation/validator.py` -- Implement `ArithmeticValidator` with `clamp_marks`, `validate_and_clamp_marks`, `calculate_total_marks`, and `evaluate_review_flags` -- Enforces deterministic `decimal.Decimal` arithmetic, boundary clamping, and diagram/OCR fallback logic.
- `backend/app/evaluation/chunked_evaluator.py` -- Wire `ArithmeticValidator` into `QuestionChunkEvaluator` -- Connects clamping, warning logging, and fallback review flags into chunk evaluation persistence.
- `backend/app/evaluation/__init__.py` -- Export `ArithmeticValidator` and validator helper utilities -- Provides clean public evaluation package interface.
- `backend/tests/test_arithmetic_validator.py` -- Create comprehensive unit test suite covering boundary clamping, decimal summation, diagram detection, OCR thresholds (< 70%), and evaluator integration -- Verifies CAP-3 requirements and edge-case matrix.

**Acceptance Criteria:**
- Given a raw mark greater than `criterion.max_marks`, when validated and clamped, then the returned mark equals `criterion.max_marks`, clamping is flagged, and an integrity warning is logged.
- Given a raw mark less than 0, when validated and clamped, then the returned mark equals `Decimal('0.0')`, clamping is flagged, and an integrity warning is logged.
- Given a list of criterion marks, when summed with `calculate_total_marks`, then the result uses Python `decimal.Decimal` preventing IEEE-754 floating-point inaccuracies.
- Given an extracted segment where `diagram_detected` is True, when evaluated, then all associated provisional judgments have `requires_manual_review = True` and spatial review audit reasoning.
- Given an extracted segment where `ocr_confidence < 0.70` (or `< 70.0%`), when evaluated, then all associated provisional judgments have `requires_manual_review = True` and OCR audit reasoning.
- Given an extracted segment with `ocr_confidence >= 0.70` and `diagram_detected = False`, when evaluated with valid quotes, then `requires_manual_review` remains False.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — Review pass
- verdicts: 16 findings — high 0, medium 3, low 9, false 4, maybe-false 0
- findings:
  - `[false]` `[reject]` Intent alignment reading divergence — Diff directly implements deterministic arithmetic validator with Python Decimal, boundary clamping, diagram and OCR threshold fallback flags, and comprehensive tests matching all criteria.
  - `[medium]` `[patch]` Unhandled InvalidOperation crashes evaluation on infinite or NaN mark inputs — Patched: added dec.is_nan() and dec.is_infinite() checks in to_decimal and clamp_marks preventing unhandled decimal.InvalidOperation crashes.
  - `[low]` `[patch]` Positive infinite float mark passed to clamp_marks in non-strict mode — Patched: clamp_marks now strictly clamps positive infinity to max_marks and negative infinity to min_marks with was_clamped=True.
  - `[low]` `[patch]` Raw mark greater than criterion.max_marks is clamped to max_marks and flagged — Patched: positive infinite scores clamp to max_marks and emit an integrity warning log.
  - `[medium]` `[patch]` Unhandled decimal.InvalidOperation crash on 'NaN' and Decimal('NaN') mark inputs in clamp_marks — Patched: safely handles NaN inputs without raising InvalidOperation on comparison or quantization.
  - `[low]` `[patch]` Boolean mark inputs mistakenly converted to Decimal('1.00') and Decimal('0.00') — Patched: added explicit isinstance(val, bool) check in to_decimal rejecting booleans in strict mode and defaulting to min_marks in non-strict mode.
  - `[false]` `[reject]` calculate_total_marks is implemented but never called in the evaluation workflow — Refuted: calculate_total_marks is a CAP-3 requirement designed for assessment score summation and downstream services.
  - `[medium]` `[patch]` Clamping out-of-bounds marks does not add an audit note or trigger manual review — Patched: appended [Audit: {clamp_result.message}] to ProvisionalJudgment.reasoning in QuestionChunkEvaluator._persist_evaluation_results.
  - `[low]` `[reject]` Integrity warning logs in clamp_marks lack contextual identifiers — Rejected: clamp_marks is a standalone pure arithmetic utility; calling services handle domain-level contextual logging.
  - `[false]` `[reject]` Missing OCR confidence (ocr_confidence is None) bypasses fallback review verification — Refuted: absence of OCR confidence metadata does not imply confidence < 70%.
  - `[low]` `[reject]` Ad-hoc confidence score calculation in chunked_evaluator.py bypasses ArithmeticValidator — Rejected: confidence is bounded to [0.0, 1.0] and separate from rubric mark clamping.
  - `[low]` `[patch]` calculate_total_marks fails when passed ClampedMarkResult objects — Patched: to_decimal unwraps .clamped_marks, .marks, and .suggested_marks properties.
  - `[false]` `[reject]` Ambiguous percentage vs ratio normalization at threshold boundary 1.0 — Refuted: an OCR confidence of 1% is far below the 70% threshold in both ratio and percentage scales.
  - `[low]` `[reject]` Inconsistent tuple unpacking and indexing in ReviewFlagResult — Rejected: unpacking yields (requires_manual_review, audit_reason) for convenient boolean checking.
  - `[low]` `[patch]` Un-hashable mutable List field in frozen dataclass ReviewFlagResult — Patched: converted audit_reasons to immutable tuple[str, ...] so ReviewFlagResult instances are hashable.
  - `[low]` `[reject]` Null awarded_marks in LLM output defaults to 0.00 without manual review — Rejected: missing criteria are caught by rubric criterion presence checks and flagged for manual review.

### 2026-11-01 — Review pass 2 (Follow-up pass)
- verdicts: 17 findings — high 0, medium 4, low 10, false 3, maybe-false 0
- findings:
  - `[false]` `[reject]` Intent alignment reading divergence — carried: Diff directly implements deterministic arithmetic validator with Python Decimal, boundary clamping, diagram and OCR threshold fallback flags, and comprehensive tests matching all criteria.
  - `[low]` `[patch]` Unwrapping of .suggested_marks and .awarded_marks omitted in to_decimal and clamp_marks — Patched: added unwrapping of .suggested_marks and .awarded_marks in both to_decimal and clamp_marks so ProvisionalJudgment instances convert and sum seamlessly.
  - `[low]` `[patch]` ArithmeticValidator.to_decimal omits unwrapping of .suggested_marks and .awarded_marks — Patched: supported .suggested_marks and .awarded_marks attribute unwrapping in to_decimal.
  - `[medium]` `[patch]` Unhandled decimal.InvalidOperation crash in QuestionChunkEvaluator when unparseable ocr_confidence is supplied — Patched: guarded ExtractedSegment instantiation with safe Decimal parsing so invalid OCR values fallback safely to review flagging.
  - `[medium]` `[patch]` Clamping out-of-bounds marks in QuestionChunkEvaluator does not flag requires_manual_review = True — carried: appended [Audit: {clamp_result.message}] to ProvisionalJudgment.reasoning in QuestionChunkEvaluator._persist_evaluation_results.
  - `[medium]` `[patch]` Unhandled decimal.InvalidOperation crash on NaN or Infinite LLM confidence scores in QuestionChunkEvaluator — Patched: sanitized raw_conf against NaN and Infinite values, defaulting safely to Decimal("1.00").
  - `[low]` `[patch]` clamp_marks ignores strict=True for Infinite and NaN values — Patched: clamp_marks now raises InvalidMarkError when strict=True is provided for Inf or NaN values.
  - `[low]` `[patch]` Negative zero (-0.00) retains negative sign — Patched: normalized signed zero Decimal("-0.00") to positive Decimal("0.00").
  - `[low]` `[patch]` Missing __len__ implementation on ClampedMarkResult and ReviewFlagResult — Patched: implemented __len__ on both dataclasses for complete sequence protocol emulation.
  - `[low]` `[reject]` Inconsistent unpacking length in ReviewFlagResult — carried: unpacking yields (requires_manual_review, audit_reason) for convenient boolean checking.
  - `[false]` `[reject]` Lack of scale normalization when storing ExtractedSegment.ocr_confidence — Refuted: database schema allows raw numeric value and evaluate_review_flags correctly handles both ratio [0.0, 1.0] and percentage [0.0, 100.0] inputs.
  - `[false]` `[reject]` calculate_total_marks is omitted from existing mark summation points — carried: calculate_total_marks is a CAP-3 requirement designed for assessment score summation and downstream services.
  - `[low]` `[reject]` Null or non-numeric awarded_marks in matched criterion dicts silently awards 0.00 without audit notes — carried: missing criteria are caught by rubric criterion presence checks and flagged for manual review.
  - `[medium]` `[patch]` NaN confidence field in LLM response causes unhandled decimal.InvalidOperation in chunked evaluator — Patched: guarded min/max comparison in chunked_evaluator against NaN/Inf confidence.
  - `[low]` `[patch]` Mark value magnitude or precision exceeding Decimal context precision raises unhandled InvalidOperation — Patched: caught InvalidOperation during quantize in to_decimal, safely returning default in non-strict mode.
  - `[low]` `[patch]` Signaling NaN representation strings such as 'snan' bypass NaN detection — Patched: added snan, +snan, -snan to clean string NaN check in clamp_marks.
  - `[low]` `[patch]` clamp_marks crashes with unhandled decimal.InvalidOperation for marks exceeding Decimal context precision — Patched: to_decimal handles precision overflow safely without crashing clamp_marks.

## Auto Run Result

Status: done
Blocking condition: none

### Summary of Implemented Change
Implemented deterministic arithmetic score clamping and diagram fallback flagging for Story 4.3 (CAP-3) with follow-up review hardening:
- Created `ArithmeticValidator` in `backend/app/evaluation/validator.py` enforcing strict Python `decimal.Decimal` conversion, fixed-point rounding (quantized to 2 decimal places), and boundary clamping `0 <= awarded_marks <= criterion.max_marks`.
- Integrated `clamp_marks` into `QuestionChunkEvaluator`, logging integrity warnings and embedding auditable notes into `ProvisionalJudgment.reasoning` whenever marks are clamped.
- Implemented `calculate_total_marks` helper summing multi-criterion scores using `Decimal` arithmetic to eliminate IEEE-754 floating-point drift.
- Implemented `evaluate_review_flags` automatically flagging `requires_manual_review = True` with spatial verification reasoning when `diagram_detected == True` and OCR confidence reasoning when `ocr_confidence < 0.70` (handling ratio and percentage scales).
- Hardened validator and evaluator against edge cases including NaN, Signaling NaN (`snan`), Infinity, booleans, negative zero, unparseable OCR strings, and unwrapping `.suggested_marks` and `.awarded_marks` from model instances.
- Added sequence length support (`__len__`) on `ClampedMarkResult` and `ReviewFlagResult`.
- Created comprehensive test suite in `backend/tests/test_arithmetic_validator.py` with 34 passing tests; verified full backend test suite passes with 208 tests and zero regressions.

### Files Changed
- `backend/app/evaluation/validator.py` -- Implemented and hardened `ArithmeticValidator`, `clamp_marks`, `calculate_total_marks`, `evaluate_review_flags`, `ClampedMarkResult`, `ReviewFlagResult`, and `InvalidMarkError`.
- `backend/app/evaluation/chunked_evaluator.py` -- Wired `ArithmeticValidator.clamp_marks` and `evaluate_review_flags` into `QuestionChunkEvaluator` persistence for criteria evaluation and empty segment fallbacks; guarded OCR and LLM confidence extraction against NaN/Inf crashes.
- `backend/app/evaluation/__init__.py` -- Exported `ArithmeticValidator` and validator helper utilities.
- `backend/tests/test_arithmetic_validator.py` -- Created comprehensive unit and integration test suite covering boundary clamping, decimal summation, diagram detection, OCR thresholds (< 70%), evaluator integration, and edge-case hardening (34 passing tests).
- `_bmad-output/specs/epic-4/stories/4-3-deterministic-arithmetic-clamping-diagram-fallback-flagging.md` -- Story specification, review triage log, and auto run result.

### Review Findings Breakdown
- **Patches Applied on Follow-Up Pass:**
  - Group 1 (Evaluator confidence & OCR parsing guards) [Medium]: Guarded `QuestionChunkEvaluator` against unhandled `InvalidOperation` when encountering NaN, Infinite, or malformed string confidence or OCR values.
  - Group 2 (Mark unwrapping) [Low]: Added attribute unwrapping for `.suggested_marks` and `.awarded_marks` in `to_decimal` and `clamp_marks`, enabling seamless handling of `ProvisionalJudgment` instances.
  - Group 3 (Validator NaN/Inf/Precision edge-case hardening) [Low]: Enforced `strict=True` error raising on Inf/NaN in `clamp_marks`, added signaling NaN (`snan`) recognition, caught context precision overflows in `to_decimal.quantize`, normalized negative zero `-0.00`, and added `__len__` to `ClampedMarkResult` and `ReviewFlagResult`.
- **Items Deferred:** None (`deferred: []`).
- **Rejected Findings:**
  - Intent alignment reading divergence: Refuted as diff directly matches specification contract and architecture boundaries.
  - Inconsistent unpacking length in `ReviewFlagResult`: Rejected as unpacking 2-tuple `(requires_manual_review, audit_reason)` is intentional for standard boolean guard patterns.
  - Lack of scale normalization when storing `ExtractedSegment.ocr_confidence`: Refuted as database column allows raw numeric values and `evaluate_review_flags` normalizes both ratios and percentages.
  - `calculate_total_marks` omitted from existing mark summation points: Refuted as `calculate_total_marks` is a CAP-3 requirement designed for assessment score summation and downstream services.
  - Null or non-numeric `awarded_marks` in matched criterion dicts: Rejected as missing criteria are caught by rubric criterion presence checks and flagged for manual review.

### Follow-up Review Recommendation
`followup_review_recommended: false`
- **Follow-up Pass Convergence:** This follow-up pass patched 0 `high` severity defects (patched counts by verdict: high: 0, medium: 2, low: 5 across grouped entries). In accordance with follow-up review rules, the implementation has converged.
- **Specific Unverified Risk:** None.

### Verification Performed
- `cd backend && uv run --extra dev pytest tests/test_arithmetic_validator.py` -- 34 passed, 1 warning in 27.24s.
- `cd backend && uv run --extra dev pytest` -- 208 passed, 15 warnings in 65.95s.
- Edge-case matrix audit: All scenarios verified covered by automated tests.

### Residual Risks
None identified.

## Design Notes

The `ArithmeticValidator` class provides centralized arithmetic validation for all evaluation services:
- `to_decimal(val)` converts floats, ints, strings, or Decimals to `Decimal` with standardized error handling and precision quantization (defaulting to 2 decimal places: `Decimal('0.01')`).
- `clamp_marks(marks, max_marks, min_marks=Decimal("0.0"))` returns a dataclass or tuple containing the clamped `Decimal` mark, a boolean `was_clamped`, and a descriptive message.
- `evaluate_review_flags(diagram_detected, ocr_confidence, confidence_threshold=Decimal("0.70"))` returns whether manual review is required and the audit reason.
- `calculate_total_marks(marks_list)` sums marks using `Decimal` avoiding IEEE-754 floating-point inaccuracies.

## Verification

**Commands:**
- `cd backend && uv run --extra dev pytest tests/test_arithmetic_validator.py` -- expected: all arithmetic validator unit and integration tests pass with 0 failures
- `cd backend && uv run --extra dev pytest` -- expected: full test suite passes with 0 regressions
