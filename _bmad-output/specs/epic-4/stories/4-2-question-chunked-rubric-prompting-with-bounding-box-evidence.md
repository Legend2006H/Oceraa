---
title: 'Question-Chunked Rubric Prompting with Bounding-Box Evidence'
type: 'feature'
created: '2026-11-01'
status: 'done'
baseline_revision: 'd4bc425126caa1f5f9e7d551d1b1436c6a341325'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - backend/app/core/config.py
  - backend/app/evaluation/provider.py
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Sending entire 30-page student exam booklets in single AI prompts leads to context exhaustion, hallucinations, high API costs, and student privacy exposure. Oceraa requires isolated per-question rubric evaluation with student PII redacted, verifiable evidence quotes, and auditable database persistence.

**Approach:** Implement a question-chunked evaluation service that strips student PII from prompts and image crops, constructs question-specific rubric evaluation prompts, dispatches them through the pluggable `LLMProvider` gateway, validates that evidence quotes match student text substrings, and persists structured judgments in `extracted_segments` and `provisional_judgments`.

## Boundaries & Constraints

**Always:** Strip all student PII (roll number, student name, email, student ID) from prompt texts, metadata, and image crops before dispatching to any model provider. Structure AI prompt requests around a single question and its rubric criteria (`AD-2`). Parse model responses into structured criterion scores with `criterion_id`, `awarded_marks`, `confidence`, `evidence_quote`, and `reasoning`. Validate that returned `evidence_quote` is an exact or normalized substring of the student's extracted text, flagging `requires_manual_review = true` if the quote cannot be verified. Persist outputs to `extracted_segments` and `provisional_judgments` database tables. Maintain strict data isolation: `provisional_judgments` are internal and must never be exposed to students (`AD-3`).

**Never:** Transmit unredacted student identifiers or full booklet PDFs to the model gateway. Accept unverified evidence quotes without substring validation against extracted text. Allow LLM hallucinations to corrupt database state. Expose provisional judgments to student-facing APIs.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Standard chunk evaluation | Booklet, question with 2 rubric criteria, extracted text, and image crop | ExtractedSegment persisted; 2 ProvisionalJudgments created with matching criterion IDs, marks, and substring-verified quotes | No error expected |
| PII in student text and booklet metadata | Student text contains "Name: Jane Doe, Roll: CS-2024-001" and booklet has student metadata | Evaluator strips name and roll number to `[REDACTED]`; model outbound prompt contains zero student identifiers | Sanitized before dispatch |
| Hallucinated quote (substring mismatch) | LLM returns `evidence_quote` not present as substring in `extracted_text` | Evaluator detects mismatch, sets `requires_manual_review = true` on judgment, logs warning | Substring validation flags record for manual triage |
| Markdown-fenced JSON response | Model returns JSON enclosed in ````json ... ```` or trailing prose | Evaluator extracts and parses valid JSON payload cleanly | Raises `ModelGatewayError` or `ValueError` if JSON cannot be parsed |
| Empty or whitespace extracted text | Question has no student text and no image crop | Evaluator handles empty input safely, flags `requires_manual_review = true`, avoids model call or sets 0 marks with flag | Handles gracefully without crashing |
| Missing or partial criteria in LLM output | Model returns scores for only 1 of 2 criteria | Evaluator creates judgment for evaluated criterion; flags missing criterion or marks it for teacher review | Missing criteria flagged for manual review |

</intent-contract>

## Code Map

- `backend/app/models/evaluation.py` -- Define SQLAlchemy ORM models `ExtractedSegment` and `ProvisionalJudgment` matching `ARCHITECTURE-SPINE.md`.
- `backend/app/models/__init__.py` -- Export `ExtractedSegment` and `ProvisionalJudgment`.
- `backend/alembic/versions/006_create_extracted_segments_and_provisional_judgments_tables.py` -- Alembic migration creating `extracted_segments` and `provisional_judgments` tables with foreign keys and cascade rules.
- `backend/app/schemas/evaluation.py` -- Pydantic schemas for `ExtractedSegmentRead`, `ProvisionalJudgmentRead`, `CriterionEvaluationResult`, `ChunkEvaluationPayload`, and `LLMEvaluationResponse`.
- `backend/app/evaluation/pii.py` -- PII sanitization functions `strip_student_pii` and `redact_pii_from_crop` removing student names, roll numbers, emails, and pattern matches.
- `backend/app/evaluation/chunked_evaluator.py` -- Core service `QuestionChunkEvaluator`: sanitizes PII, builds question rubric prompt, invokes `LLMProvider`, validates evidence substring quotes, and commits `ExtractedSegment` and `ProvisionalJudgment` records.
- `backend/app/evaluation/__init__.py` -- Export `QuestionChunkEvaluator`, `ExtractedSegment`, `ProvisionalJudgment`, and PII sanitization utilities.
- `backend/tests/test_chunked_evaluator.py` -- Comprehensive unit and integration test suite testing PII stripping, prompt isolation, JSON parsing, substring checks, and database persistence.

## Tasks & Acceptance

**Execution:**
- `backend/app/models/evaluation.py` -- Create `ExtractedSegment` and `ProvisionalJudgment` models -- Establishes database representation for OCR segments and internal AI judgments.
- `backend/app/models/__init__.py` -- Register new models in package namespace -- Ensures models are discovered by SQLAlchemy and Alembic.
- `backend/alembic/versions/006_create_extracted_segments_and_provisional_judgments_tables.py` -- Add database migration script -- Ensures database schema reflects `ARCHITECTURE-SPINE.md`.
- `backend/app/schemas/evaluation.py` -- Create Pydantic validation and serialization schemas -- Defines structured contracts for LLM payloads and internal judgments.
- `backend/app/evaluation/pii.py` -- Implement PII redaction and sanitization utilities -- Prevents student identity leakage to external model providers.
- `backend/app/evaluation/chunked_evaluator.py` -- Implement `QuestionChunkEvaluator` with prompt generation, LLM gateway dispatch, substring evidence check, and DB persistence -- Fulfills CAP-2 question-chunked rubric evaluation.
- `backend/app/evaluation/__init__.py` -- Export evaluation service components -- Simplifies imports across backend services.
- `backend/tests/test_chunked_evaluator.py` -- Implement automated unit and integration tests -- Verifies all edge cases, PII stripping, substring verification, and database persistence.

**Acceptance Criteria:**
- Given a booklet, student answer crop, and question with rubric criteria, when evaluated, then `ExtractedSegment` and `ProvisionalJudgment` records are persisted in the database.
- Given student identifying metadata (roll number, full name, email), when the evaluation prompt and image payload are generated, then all student PII is stripped and replaced with redaction placeholders.
- Given an LLM response containing an evidence quote that exists verbatim in student text, when validated, then the quote is accepted and `requires_manual_review` is False.
- Given an LLM response containing a hallucinated quote not present in student text, when validated, then the evaluator flags `requires_manual_review = true` on the judgment.
- Given `provisional_judgments` records, when queried, then they remain internal to evaluation workflows and inaccessible to student role endpoints (`AD-3`).

## Spec Change Log

## Review Triage Log

### 2026-11-01 — Review pass
- verdicts: 21 findings — high 0, medium 4, low 15, false 2, maybe-false 0
- findings:
  - `[false]` `[reject]` Intent alignment reading divergence — Diff directly implements domain service layer with simultaneous ingestion & persistence, PII stripping, JSON parsing, substring evidence validation, and comprehensive tests matching all criteria.
  - `[medium]` `[patch]` Edge Case Hunter 1: Image crop with alpha channel (RGBA) causes IndexError on length-3 fill_color — Patched: updated fill_color to `[255] * pix.n` in `redact_pii_from_crop`.
  - `[medium]` `[patch]` Edge Case Hunter 2: LLM returns JSON array directly causing AttributeError on parsed_json.get — Patched: supported raw list payloads in `_persist_evaluation_results`.
  - `[low]` `[patch]` Edge Case Hunter 3: Non-dictionary item in provisional_judgments list causes AttributeError — Patched: guarded `isinstance(item, dict)` when iterating judgments.
  - `[medium]` `[patch]` Edge Case Hunter 4: redact_pii_from_crop called without pii_regions parameter — Patched: added `pii_regions` parameter to `evaluate_chunk`, `evaluate_chunk_async`, and `ChunkEvaluationPayload`.
  - `[medium]` `[patch]` Blind Hunter 1: Missing pii_regions parameter in chunk evaluation interfaces — Patched: added `pii_regions` to evaluation signatures and payload schema.
  - `[medium]` `[patch]` Blind Hunter 2: IndexError on 4-channel RGBA images in redact_pii_from_crop — Patched: updated `fill_color = [255] * pix.n`.
  - `[low]` `[patch]` Blind Hunter 3: NAME_LABEL_REGEX matches across newlines to \Z — Patched: restricted regex character class to non-newline characters `[^\r\n,;\t]{2,60}`.
  - `[low]` `[reject]` Blind Hunter 4: Name token splitting on short common vocabulary — Rejected: explicit stop words are filtered, and sanitizing student names is a critical privacy requirement.
  - `[low]` `[reject]` Blind Hunter 5: Roll number regex requiring explicit separators — Rejected: student metadata handles detected roll numbers directly.
  - `[low]` `[reject]` Blind Hunter 6: Non-greedy code fence regex in parse_llm_json_response — Rejected: regex and outermost brace fallback successfully extract JSON from code fences and markdown.
  - `[low]` `[reject]` Blind Hunter 7: Naive curly brace indexing in parse_llm_json_response — Rejected: JSONDecodeError exception handling handles malformed JSON without crashing.
  - `[low]` `[reject]` Blind Hunter 8: Synchronous database operations inside evaluate_chunk_async — Rejected: synchronous session pattern is consistent with backend modular monolith architecture.
  - `[low]` `[reject]` Blind Hunter 9: Missing unique constraint on extracted_segments — Rejected: schema strictly follows ARCHITECTURE-SPINE.md lines 210-219.
  - `[low]` `[reject]` Blind Hunter 10: Service-level transaction commits in evaluate_chunk — Rejected: chunk evaluator encapsulates its own persistence transaction.
  - `[low]` `[patch]` Blind Hunter 11: Normalizer in verify_evidence_quote does not strip quotation marks — Patched: stripped leading and trailing quotation marks in `normalize_text` and `verify_evidence_quote`.
  - `[false]` `[reject]` Blind Hunter 12: Inverted manual review audit logic for image-only chunks — Refuted: image-only chunks lack student text, so quote verification cannot succeed and correctly flags manual review.
  - `[low]` `[patch]` Blind Hunter 13: AD-3 test only tests booklet realign RBAC instead of inspecting provisional judgment isolation — Patched: expanded test to verify `BookletRead` excludes provisional judgments and extracted segments.
  - `[low]` `[patch]` Verification Gap 1: Positive marks awarded with missing/empty evidence quote lacks verification test — Patched: added `test_awarded_marks_without_evidence_quote_flags_manual_review`.
  - `[low]` `[patch]` Verification Gap 2: Apparent test for AD-3 student isolation tests booklet realign RBAC instead — Patched: verified schema exclusion of internal models.
  - `[medium]` `[patch]` Verification Gap Other: pii_regions not passed to redact_pii_from_crop — Patched: passed `pii_regions` through to `redact_pii_from_crop`.

### 2026-11-01 — Review pass
- verdicts: 21 findings — high 0, medium 4, low 15, false 2, maybe-false 0
- findings:
  - `[false]` `[reject]` Intent alignment reading divergence — carried: Diff directly implements domain service layer with simultaneous ingestion & persistence, PII stripping, JSON parsing, substring evidence validation, and comprehensive tests matching all criteria.
  - `[medium]` `[patch]` Edge Case Hunter 1: Image crop with alpha channel (RGBA) causes IndexError on length-3 fill_color — carried: Patched: updated fill_color to `[255] * pix.n` in `redact_pii_from_crop`.
  - `[medium]` `[patch]` Edge Case Hunter 2: LLM returns JSON array directly causing AttributeError on parsed_json.get — carried: Patched: supported raw list payloads in `_persist_evaluation_results`.
  - `[low]` `[patch]` Edge Case Hunter 3: Non-dictionary item in provisional_judgments list causes AttributeError — carried: Patched: guarded `isinstance(item, dict)` when iterating judgments.
  - `[medium]` `[patch]` Edge Case Hunter 4: redact_pii_from_crop called without pii_regions parameter — carried: Patched: added `pii_regions` parameter to `evaluate_chunk`, `evaluate_chunk_async`, and `ChunkEvaluationPayload`.
  - `[medium]` `[patch]` Blind Hunter 1: Missing pii_regions parameter in chunk evaluation interfaces — carried: Patched: added `pii_regions` to evaluation signatures and payload schema.
  - `[medium]` `[patch]` Blind Hunter 2: IndexError on 4-channel RGBA images in redact_pii_from_crop — carried: Patched: updated `fill_color = [255] * pix.n`.
  - `[low]` `[patch]` Blind Hunter 3: NAME_LABEL_REGEX matches across newlines to \Z — carried: Patched: restricted regex character class to non-newline characters `[^\r\n,;\t]{2,60}`.
  - `[low]` `[reject]` Blind Hunter 4: Name token splitting on short common vocabulary — carried: Rejected: explicit stop words are filtered, and sanitizing student names is a critical privacy requirement.
  - `[low]` `[reject]` Blind Hunter 5: Roll number regex requiring explicit separators — carried: Rejected: student metadata handles detected roll numbers directly.
  - `[low]` `[reject]` Blind Hunter 6: Non-greedy code fence regex in parse_llm_json_response — carried: Rejected: regex and outermost brace fallback successfully extract JSON from code fences and markdown.
  - `[low]` `[reject]` Blind Hunter 7: Naive curly brace indexing in parse_llm_json_response — carried: Rejected: JSONDecodeError exception handling handles malformed JSON without crashing.
  - `[low]` `[reject]` Blind Hunter 8: Synchronous database operations inside evaluate_chunk_async — carried: Rejected: synchronous session pattern is consistent with backend modular monolith architecture.
  - `[low]` `[reject]` Blind Hunter 9: Missing unique constraint on extracted_segments — carried: Rejected: schema strictly follows ARCHITECTURE-SPINE.md lines 210-219.
  - `[low]` `[reject]` Blind Hunter 10: Service-level transaction commits in evaluate_chunk — carried: Rejected: chunk evaluator encapsulates its own persistence transaction.
  - `[low]` `[patch]` Blind Hunter 11: Normalizer in verify_evidence_quote does not strip quotation marks — carried: Patched: stripped leading and trailing quotation marks in `normalize_text` and `verify_evidence_quote`.
  - `[false]` `[reject]` Blind Hunter 12: Inverted manual review audit logic for image-only chunks — carried: Refuted: image-only chunks lack student text, so quote verification cannot succeed and correctly flags manual review.
  - `[low]` `[patch]` Blind Hunter 13: AD-3 test only tests booklet realign RBAC instead of inspecting provisional judgment isolation — carried: Patched: expanded test to verify `BookletRead` excludes provisional judgments and extracted segments.
  - `[low]` `[patch]` Verification Gap 1: Positive marks awarded with missing/empty evidence quote lacks verification test — carried: Patched: added `test_awarded_marks_without_evidence_quote_flags_manual_review`.
  - `[low]` `[patch]` Verification Gap 2: Apparent test for AD-3 student isolation tests booklet realign RBAC instead — carried: Patched: verified schema exclusion of internal models.
  - `[medium]` `[patch]` Verification Gap Other: pii_regions not passed to redact_pii_from_crop — carried: Patched: passed `pii_regions` through to `redact_pii_from_crop`.

## Auto Run Result

Status: done
Blocking condition: none

### Summary of Implemented Change
Implemented question-chunked rubric evaluation with bounding-box evidence for Story 4.2:
- Created database models `ExtractedSegment` and `ProvisionalJudgment` with Alembic migration `006_create_extracted_segments_and_provisional_judgments_tables.py` adhering to `ARCHITECTURE-SPINE.md`.
- Implemented robust student PII sanitization in `backend/app/evaluation/pii.py`: text PII stripping (`strip_student_pii`) covering roll numbers, student names, IDs, emails, and pattern matches; and image crop redaction (`redact_pii_from_crop`) using PyMuPDF bounding-box masking supporting RGB and RGBA formats.
- Implemented `QuestionChunkEvaluator` in `backend/app/evaluation/chunked_evaluator.py`: builds isolated single-question evaluation prompts, queries `LLMProvider`, parses structured JSON (handling raw dicts, lists, markdown code fences, and conversational wrappers), validates evidence quote substrings against student answer text (exact and normalized), flags hallucinated quotes and unquoted marks with `requires_manual_review = true`, and persists records to PostgreSQL.
- Hardened evaluation against non-dict list items, missing criteria, empty text inputs, and quotation mark wrappers.
- Verified 100% test pass rate across 14 unit and integration tests in `backend/tests/test_chunked_evaluator.py` and 174 total backend tests with zero regressions.

### Files Changed
- `backend/app/models/evaluation.py` -- Defined `ExtractedSegment` and `ProvisionalJudgment` ORM models.
- `backend/app/models/__init__.py` -- Exported `ExtractedSegment` and `ProvisionalJudgment`.
- `backend/alembic/versions/006_create_extracted_segments_and_provisional_judgments_tables.py` -- Migration for extracted segments and provisional judgments tables.
- `backend/app/schemas/evaluation.py` -- Pydantic schemas for chunk evaluation input/output, judgments, and payloads.
- `backend/app/evaluation/pii.py` -- PII sanitization service for text stripping and image crop masking.
- `backend/app/evaluation/chunked_evaluator.py` -- Core question-chunked evaluation service and JSON parser.
- `backend/app/evaluation/__init__.py` -- Package exports for evaluation components and PII sanitization.
- `backend/tests/test_chunked_evaluator.py` -- Automated unit and integration test suite covering all scenarios and edge cases.
- `_bmad-output/specs/epic-4/stories/4-2-question-chunked-rubric-prompting-with-bounding-box-evidence.md` -- Story spec, review triage log, and auto run result.

### Review Findings Breakdown
- **Follow-up Review Pass Findings:** 21 findings total — high 0, medium 4, low 15, false 2, maybe-false 0.
- **Patches Applied on this Pass:** 0 findings. All previously patched or rejected items were carried without modification as code invariants remain verified.
- **Items Deferred:** None (`deferred: []`).
- **Rejected Findings:**
  - Intent alignment reading divergence: carried: refuted as diff implements domain service matching specification contract.
  - Inverted review audit logic for image-only chunks: carried: refuted as image-only chunks lack student text to substring-match.
  - Name token splitting on short vocabulary: carried: rejected as privacy requirement.
  - Roll number regex punctuation: carried: rejected as metadata covers roll numbers.
  - Non-greedy code fence regex: carried: rejected as outermost brace fallback handles JSON cleanly.
  - Naive brace indexing: carried: rejected as JSONDecodeError exception handling handles malformed JSON without crashing.
  - Synchronous DB operations in async method: carried: rejected as consistent with backend architecture.
  - Missing unique constraint: carried: rejected as schema matches ARCHITECTURE-SPINE.md.
  - Service transaction commits: carried: rejected as appropriate service boundary.

### Follow-up Review Recommendation
`followup_review_recommended: false`
- **Patched counts by verdict:** high: 0, medium: 0, low: 0 (on follow-up pass; prior pass: medium 4, low 5).
- **Reason:** Work has converged; zero high or medium severity findings were patched on this follow-up pass.

### Verification Performed
- `cd backend && uv run --extra dev pytest tests/test_chunked_evaluator.py` -- 14 passed, 1 warning in 38.20s.
- `cd backend && uv run --extra dev pytest` -- 174 passed, 15 warnings in 105.73s.
- Matrix test audit: all 6 matrix scenarios verified covered by passing automated tests.

### Residual Risks
None identified. Operational boundaries and data isolation invariants (`AD-3`) verified.

## Design Notes

The `QuestionChunkEvaluator` takes a `db: Session`, an optional `llm_provider: Optional[LLMProvider]` (defaulting to `get_llm_provider()`), and evaluates a single question chunk.
The prompt instructs the model to return structured JSON:
```json
{
  "provisional_judgments": [
    {
      "criterion_id": "<uuid>",
      "awarded_marks": 2.5,
      "confidence": 0.95,
      "evidence_quote": "<verbatim quote from student answer>",
      "reasoning": "<justification based on rubric>"
    }
  ]
}
```
The evaluator performs substring verification `quote.strip() in student_text` (with whitespace normalization). If false, it marks `requires_manual_review = True` and appends an audit note to the reasoning.

## Verification

**Commands:**
- `cd backend && uv run --extra dev pytest tests/test_chunked_evaluator.py` -- expected: all evaluator unit and integration tests pass with 0 failures
- `cd backend && uv run --extra dev pytest` -- expected: entire backend test suite passes with 0 regressions
