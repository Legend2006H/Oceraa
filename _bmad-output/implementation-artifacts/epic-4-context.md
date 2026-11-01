# Epic 4 Context: AI Evaluation Engine with Evidence-Linked Provisional Scoring

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Implement question-chunked multimodal evaluation, strict deterministic mark validation, and diagram fallback flagging.

## Stories

- Story 4.1: Abstract Model Gateway Adapter & Rate-Limited Worker Queue
- Story 4.2: Question-Chunked Rubric Prompting with Bounding-Box Evidence
- Story 4.3: Deterministic Arithmetic Clamping & Diagram Fallback Flagging

## Requirements & Constraints

- Abstract Model Gateway:
  - Abstract base class `LLMProvider` with method `evaluate_question_chunk(prompt, image_crops)`.
  - Adapter implementation using `LiteLLM` with enterprise Zero-Data-Retention (ZDR) configuration.
  - Worker queue throttled to max 50 requests per minute with exponential backoff on HTTP 429 (2s, 4s, 8s, up to 4 retries).
  - Configurable model selection (e.g., `gemini/gemini-1.5-pro`, `gpt-4o`, `claude-3-5-sonnet`) via environment variables.
- Question-Chunked Rubric Prompting:
  - Never send entire 30-page booklets in one prompt (`AD-2`).
  - Extract specific image snippet/crop for Question N and dispatch a single-question evaluation prompt.
  - Strip student roll numbers and names from image crops prior to model transmission.
  - Model must return structured JSON: `{criterion_id, awarded_marks, evidence_quote, reasoning, confidence}`.
  - Persist outputs to `extracted_segments` and `provisional_judgments` tables.
  - Hallucination safeguard: evidence quotes must substring-match extracted student answer text.
- Deterministic Arithmetic Clamping & Diagram Fallback Flagging:
  - Strict Python validator enforcing `0 <= awarded_marks <= criterion.max_marks` using `decimal.Decimal`.
  - Deterministically clamp LLM marks exceeding maximum limit and log warnings.
  - If a hand-drawn diagram is detected or OCR confidence < 70%, set `requires_manual_review = true` and `provisional_marks = NULL`.
- Data Isolation:
  - AI provisional judgments are strictly internal and hidden from student-facing endpoints (`AD-3`).
- Automated tests:
  - `tests/test_model_gateway.py` (retries, rate limiting, provider switching).
  - `tests/test_chunked_evaluator.py` (JSON structure, criterion mapping, quote validation).
  - `tests/test_arithmetic_validator.py` (clamping, boundary limits, diagram fallback flagging).

## Technical Decisions

- Architecture: Modular Monolith (FastAPI + SQLAlchemy + Alembic).
- LiteLLM gateway adapter for provider abstraction with zero-data-retention.
- Decimal precision (`decimal.Decimal`) for all arithmetic calculations (`AD-4`).
- Storage in PostgreSQL tables `extracted_segments` and `provisional_judgments`.

## Cross-Story Dependencies

- Epic 4 depends on Epic 1 (Core Infrastructure & Auth), Epic 2 (Course, Assessment & Rubric Models), and Epic 3 (Booklet Ingestion & S3 Storage).
- Story 4.2 depends on Story 4.1 (Gateway) and Story 2.2 (Assessment Rubrics).
- Story 4.3 depends on Story 4.2 (Provisional Judgments).
