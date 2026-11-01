---
id: SPEC-epic-4
companions:
  - ../../planning-artifacts/architecture/architecture-oceraa-2026-10-29/ARCHITECTURE-SPINE.md
  - ../../implementation-artifacts/epic-4-context.md
sources:
  - ../../planning-artifacts/prds/prd-oceraa-2026-10-29/prd.md
  - ../../implementation-artifacts/epics-and-stories.md
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability — consult them only if you need narrative rationale or prose color this contract intentionally omits.

# Epic 4: AI Evaluation Engine with Evidence-Linked Provisional Scoring

## Why

Evaluating handwritten university examination answers manually is slow, inconsistent, and burdensome for teachers. Oceraa requires an AI evaluation engine that provides accurate provisional grading while preventing hallucinations, arithmetic drift, and unauthorized grade exposure. By isolating evaluation to individual question chunks, quoting student text verbatim, clamping marks deterministically in Python, and routing hand-drawn diagrams to human review, Oceraa establishes transparent and auditable provisional grading.

## Capabilities

- **CAP-1**
  - **intent:** Developers and system operators can route evaluations through configurable multimodal LLM providers with rate-limiting and retry resilience.
  - **success:** The `LLMProvider` abstract gateway supports LiteLLM integration (Gemini 1.5 Pro, GPT-4o, Claude 3.5 Sonnet) with zero-data-retention, handles HTTP 429 rate limits via exponential backoff (2s, 4s, 8s, up to 4 retries), and enforces a maximum dispatch rate of 50 requests per minute.
- **CAP-2**
  - **intent:** The system evaluates student answers on a per-question basis against multi-criteria rubrics and records structured provisional scores backed by verbatim quotes.
  - **success:** The evaluator processes question-specific image crops (with student identifying metadata redacted), queries the model with rubric criteria, parses structured JSON responses into `provisional_judgments`, and validates that evidence quotes match substrings in extracted text.
- **CAP-3**
  - **intent:** Deterministic mathematical validation clamps scores to rubric maximums and flags low-confidence or diagram-heavy answers for mandatory human review.
  - **success:** Python arithmetic checks ensure `0 <= awarded_marks <= criterion.max_marks` using `decimal.Decimal`, clamping out-of-bound marks, and answers with detected diagrams or OCR confidence < 70% are flagged with `requires_manual_review = true` and left unassigned for teacher grading.

## Constraints

- Modular monolith architecture following `ARCHITECTURE-SPINE.md` with FastAPI, SQLAlchemy, and Alembic.
- Zero-Data-Retention (ZDR) configuration enforced on all LLM provider requests.
- Strict data isolation: `provisional_judgments` remain internal and inaccessible to student endpoints (`AD-3`).
- Chunked evaluation invariant: prompt payloads are isolated per question snippet; entire booklets are never sent in a single prompt (`AD-2`).
- Fixed-point arithmetic: all mark calculations and clamping are performed using Python `decimal.Decimal` (`AD-4`).
- PII sanitization: student roll numbers, names, and identifiers are stripped from image crops prior to model dispatch.

## Non-goals

- Teacher split-screen review UI and mark approval workflow (scoped to Epic 5).
- Direct student grade publication and clarification dispute workflows (scoped to Epic 6).
- OBE / NBA outcome attainment calculations and Excel export (scoped to Epic 7).

## Success signal

- A question evaluation request yields structured provisional marks within rubric bounds, verbatim quotes matching student text, automatic clamping on excess marks, and appropriate triage flags for diagram questions with zero LLM calculation drift.
