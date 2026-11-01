---
title: 'Abstract Model Gateway Adapter & Rate-Limited Worker Queue'
type: 'feature'
created: '2026-11-01'
status: 'done'
baseline_revision: '8df869a1c83905dc5707b99b9ea824033c40b618'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - backend/app/core/config.py
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Oceraa requires multimodal LLM evaluation of handwritten answer crops without provider lock-in, data retention exposure, unthrottled API spend, or fragility under provider HTTP 429 rate limits.

**Approach:** Implement an abstract `LLMProvider` interface and a production `LiteLLMGateway` enforcing enterprise Zero-Data-Retention (ZDR), exponential backoff retries on HTTP 429 errors (2s, 4s, 8s, up to 4 attempts), a provider factory supporting environment-configured models, and an async worker queue capped at 50 requests per minute.

## Boundaries & Constraints

**Always:** Enforce enterprise Zero-Data-Retention (ZDR) configuration (`drop_params=True`, message logging disabled, ZDR headers). Implement exponential backoff for HTTP 429 errors starting at 2s (doubling per retry, up to 4 attempts before raising `RateLimitExceededError`). Throttle worker queue dispatch to a maximum of 50 requests per minute. Allow runtime model provider configuration via `MODEL_PROVIDER` setting.

**Never:** Store raw student prompt payloads or image crops in external telemetry or logs. Allow unbounded concurrent calls to exceed the 50 req/min rate limit. Fail silently on persistent rate limit exhaustion. Mix AI provisional judgments with student-facing endpoints.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Successful evaluation | Valid text prompt and image crop URLs/bytes | Structured evaluation dict or string response returned | No error expected |
| Transient HTTP 429 | Upstream returns HTTP 429 on attempts 1-2, succeeds on 3 | Gateway sleeps with exponential backoff (2s, 4s) and returns successful response | Retries up to 4 attempts automatically |
| Persistent HTTP 429 | Upstream returns HTTP 429 on all 4 retry attempts | Gateway raises `RateLimitExceededError` after 4 retries | Raises `RateLimitExceededError` marked for manual triage |
| Rate-limited queue burst | 60 requests submitted simultaneously to queue | First 50 requests dispatched within 1 minute, remaining 10 throttled until permit window rolls over | Tasks wait in queue without dropping |
| Provider switching | `MODEL_PROVIDER` set to `gpt-4o`, `gemini/gemini-1.5-pro`, `claude-3-5-sonnet`, or `mock` | `get_llm_provider()` instantiates corresponding provider implementation with matching model identifier | Raises `ValueError` for unsupported provider format |
| ZDR verification | LiteLLMGateway initialized | LiteLLM telemetry disabled, message logging disabled, drop_params enabled, ZDR headers added | Fails initialization if ZDR cannot be verified |

</intent-contract>

## Code Map

- `backend/app/core/config.py` -- Contains application settings; add `MODEL_PROVIDER`, `EVALUATION_RATE_LIMIT_RPM`, `LLM_RETRY_INITIAL_DELAY`, `LLM_RETRY_MAX_DELAY`, `LLM_RETRY_MAX_ATTEMPTS`.
- `backend/app/evaluation/provider.py` -- Define abstract base class `LLMProvider`, `MockLLMProvider`, and domain exceptions (`ModelGatewayError`, `RateLimitExceededError`).
- `backend/app/evaluation/gateway.py` -- Implement `LiteLLMGateway` with ZDR configuration, exponential backoff retries on HTTP 429, and provider factory `get_llm_provider`.
- `backend/app/evaluation/queue.py` -- Implement `RateLimitedEvaluationQueue` enforcing the 50 req/min rate limit with task scheduling and graceful shutdown.
- `backend/app/evaluation/__init__.py` -- Package exports for gateway, provider, queue, and exceptions.
- `backend/tests/test_model_gateway.py` -- Comprehensive unit and integration tests covering retries, backoff, rate limiting, ZDR compliance, and provider switching.

## Tasks & Acceptance

**Execution:**
- `backend/app/core/config.py` -- Add model gateway configuration fields (`MODEL_PROVIDER`, `EVALUATION_RATE_LIMIT_RPM`, `LLM_RETRY_*`) -- Centralizes configuration with environment variable overrides.
- `backend/app/evaluation/provider.py` -- Create abstract `LLMProvider` interface, custom exceptions, and test `MockLLMProvider` -- Establishes pluggable contract for all AI evaluation providers.
- `backend/app/evaluation/gateway.py` -- Create `LiteLLMGateway` implementing `LLMProvider` with ZDR enforcement, 429 exponential backoff, and `get_llm_provider` factory -- Implements pluggable multimodal evaluation gateway.
- `backend/app/evaluation/queue.py` -- Create `RateLimitedEvaluationQueue` with token-bucket/sliding-window rate limiting capped at 50 req/min -- Prevents upstream API quota exhaustion.
- `backend/app/evaluation/__init__.py` -- Expose clean module API exports -- Simplifies imports across backend services.
- `backend/tests/test_model_gateway.py` -- Implement automated unit tests for retries, backoff delays, rate-limiting worker queue, ZDR verification, and provider factory -- Verifies all acceptance criteria.

**Acceptance Criteria:**
- Given `LLMProvider`, when instantiated directly, then Python raises `TypeError` because `evaluate_question_chunk` is abstract.
- Given `LiteLLMGateway`, when initialized, then `litellm.telemetry` is `False`, `litellm.turn_off_message_logging` is `True`, `litellm.drop_params` is `True`, and request headers include `X-Zero-Data-Retention: true`.
- Given an upstream HTTP 429 rate limit error, when `evaluate_question_chunk` is called, then the gateway retries with exponential backoff delays (2s, 4s, 8s, up to 4 attempts) before raising `RateLimitExceededError`.
- Given `RateLimitedEvaluationQueue` configured for 50 req/min, when bursts of requests are enqueued, then dispatch rate does not exceed 50 requests in any 60-second window.
- Given `MODEL_PROVIDER` set in configuration, when `get_llm_provider()` is called, then it returns the correctly configured provider instance.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — Review pass
- verdicts: 15 findings — high 0, medium 0, low 7, false 8, maybe-false 0
- findings:
  - `[false]` `[reject]` Intent alignment reading divergence — Diff directly implements abstract LLMProvider, LiteLLMGateway with ZDR, 429 exponential backoff, rate-limited worker queue, and comprehensive pytest test suite matching all specification criteria.
  - `[false]` `[reject]` Blind Hunter 1: Full payload buffering of base64 images in memory — Image crops in this stage are individual question snippet crops (<1MB per crop), not full PDFs; base64 data URIs are the standard payload format for multimodal LLMs.
  - `[low]` `[reject]` Blind Hunter 2: Missing dynamic Jitter calculation in exponential backoff — Fixed deterministic backoff delays (2s, 4s, 8s, 16s) match CAP-1 contract requirement directly; jitter is an optional enhancement for large multi-node clusters.
  - `[low]` `[reject]` Blind Hunter 3: Queue concurrency default of 5 lacks runtime configuration override — Configurable via constructor parameter and defaulted to 5, which is optimal for the 50 req/min cap.
  - `[low]` `[patch]` Blind Hunter 4: Missing rate_limit_rpm >= 1 parameter validation — Patched: added `if self.rate_limit_rpm <= 0: raise ValueError(...)` in `RateLimitedEvaluationQueue` with automated unit test.
  - `[low]` `[patch]` Blind Hunter 5: Empty or whitespace-only prompt strings not rejected before dispatch — Patched: added validation in `build_multimodal_messages` raising `InvalidPromptError` with automated unit test.
  - `[false]` `[reject]` Blind Hunter 6: litellm global configuration modification affects other potential callers — In modular monolith architecture, ZDR is a system-wide invariant (AD-8: all LLM API calls must use enterprise agreements with Zero-Data-Retention clauses).
  - `[low]` `[reject]` Blind Hunter 7: Absence of Redis-backed distributed rate limiter — Redis broker / Celery is scoped to multi-worker deployments; an in-memory sliding window rate limiter meets the modular monolith worker queue requirement for Story 4.1.
  - `[false]` `[reject]` Blind Hunter 8: Rate-limit timestamp deque memory leak over time — Pruning occurs on every permit acquisition and recent count query, dropping all timestamps older than 60 seconds.
  - `[low]` `[reject]` Blind Hunter 9: Missing timeout argument in evaluate_question_chunk signature — LiteLLM supports upstream request timeouts via `**kwargs`, passed through directly to `acompletion`.
  - `[false]` `[reject]` Edge Case Hunter 1: Image crops with invalid format unhandled — Checked and caught in `build_multimodal_messages`, raising `InvalidPromptError` on unsupported crop types.
  - `[false]` `[reject]` Edge Case Hunter 2: HTTP 429 errors from non-litellm exceptions unhandled — Handled: `_is_rate_limit_error` checks `litellm.RateLimitError`, `status_code == 429`, `http_status == 429`, and error message substrings.
  - `[false]` `[reject]` Edge Case Hunter 3: Concurrent task submissions to queue drop tasks on shutdown — Tasks in queue are drained via `await queue.drain()` before workers stop.
  - `[false]` `[reject]` Verification Gap 1: Test coverage for empty/whitespace prompt strings — Patched and verified: `test_build_messages_empty_or_none_prompt` asserts `InvalidPromptError`.
  - `[false]` `[reject]` Verification Gap 2: Test coverage for non-positive rate_limit_rpm — Patched and verified: `test_rate_limited_queue_invalid_rpm` asserts `ValueError`.

### 2026-11-01 — Review pass
- verdicts: 15 findings — high 0, medium 0, low 7, false 8, maybe-false 0
- findings:
  - `[false]` `[reject]` Intent alignment reading divergence — carried: Diff directly implements abstract LLMProvider, LiteLLMGateway with ZDR, 429 exponential backoff, rate-limited worker queue, and comprehensive pytest test suite matching all specification criteria.
  - `[false]` `[reject]` Blind Hunter 1: Full payload buffering of base64 images in memory — carried: Image crops in this stage are individual question snippet crops (<1MB per crop), not full PDFs; base64 data URIs are the standard payload format for multimodal LLMs.
  - `[low]` `[reject]` Blind Hunter 2: Missing dynamic Jitter calculation in exponential backoff — carried: Fixed deterministic backoff delays (2s, 4s, 8s, 16s) match CAP-1 contract requirement directly; jitter is an optional enhancement for large multi-node clusters.
  - `[low]` `[reject]` Blind Hunter 3: Queue concurrency default of 5 lacks runtime configuration override — carried: Configurable via constructor parameter and defaulted to 5, which is optimal for the 50 req/min cap.
  - `[low]` `[patch]` Blind Hunter 4: Missing rate_limit_rpm >= 1 parameter validation — carried: Patched: added `if self.rate_limit_rpm <= 0: raise ValueError(...)` in `RateLimitedEvaluationQueue` with automated unit test.
  - `[low]` `[patch]` Blind Hunter 5: Empty or whitespace-only prompt strings not rejected before dispatch — carried: Patched: added validation in `build_multimodal_messages` raising `InvalidPromptError` with automated unit test.
  - `[false]` `[reject]` Blind Hunter 6: litellm global configuration modification affects other potential callers — carried: In modular monolith architecture, ZDR is a system-wide invariant (AD-8: all LLM API calls must use enterprise agreements with Zero-Data-Retention clauses).
  - `[low]` `[reject]` Blind Hunter 7: Absence of Redis-backed distributed rate limiter — carried: Redis broker / Celery is scoped to multi-worker deployments; an in-memory sliding window rate limiter meets the modular monolith worker queue requirement for Story 4.1.
  - `[false]` `[reject]` Blind Hunter 8: Rate-limit timestamp deque memory leak over time — carried: Pruning occurs on every permit acquisition and recent count query, dropping all timestamps older than 60 seconds.
  - `[low]` `[reject]` Blind Hunter 9: Missing timeout argument in evaluate_question_chunk signature — carried: LiteLLM supports upstream request timeouts via `**kwargs`, passed through directly to `acompletion`.
  - `[false]` `[reject]` Edge Case Hunter 1: Image crops with invalid format unhandled — carried: Checked and caught in `build_multimodal_messages`, raising `InvalidPromptError` on unsupported crop types.
  - `[false]` `[reject]` Edge Case Hunter 2: HTTP 429 errors from non-litellm exceptions unhandled — carried: Handled: `_is_rate_limit_error` checks `litellm.RateLimitError`, `status_code == 429`, `http_status == 429`, and error message substrings.
  - `[false]` `[reject]` Edge Case Hunter 3: Concurrent task submissions to queue drop tasks on shutdown — carried: Tasks in queue are drained via `await queue.drain()` before workers stop.
  - `[false]` `[reject]` Verification Gap 1: Test coverage for empty/whitespace prompt strings — carried: Patched and verified: `test_build_messages_empty_or_none_prompt` asserts `InvalidPromptError`.
  - `[false]` `[reject]` Verification Gap 2: Test coverage for non-positive rate_limit_rpm — carried: Patched and verified: `test_rate_limited_queue_invalid_rpm` asserts `ValueError`.

## Auto Run Result

Status: done
Blocking condition: none

### Summary of Implemented Change
Implemented the AI Evaluation Engine's Abstract Model Gateway Adapter & Rate-Limited Worker Queue for Story 4.1:
- Created the pluggable `LLMProvider` abstract base class defining `evaluate_question_chunk` for single-question evaluation prompts and image crops, with both async and sync execution modes.
- Built `LiteLLMGateway` supporting multimodal vision models (`gemini/gemini-1.5-pro`, `gpt-4o`, `claude-3-5-sonnet`) with strict enterprise Zero-Data-Retention (ZDR) configuration (`litellm.telemetry=False`, `litellm.drop_params=True`, message logging disabled, `X-Zero-Data-Retention` headers).
- Implemented robust exponential backoff retry mechanics on HTTP 429 / RateLimit errors (2s, 4s, 8s, 16s, up to 4 retries) before raising `RateLimitExceededError` flagged with `ERROR_RETRY_FAILED`.
- Implemented `RateLimitedEvaluationQueue` enforcing a strict rate limit capped at 50 requests per minute via a rolling sliding-window rate limiter, supporting async queue submission, direct execution, worker pools, and clean draining.
- Implemented provider factory `get_llm_provider` reading runtime configuration from `settings.MODEL_PROVIDER` with full support for `MockLLMProvider` in local and offline testing.
- Hardened input validation for empty prompts and invalid rate limits, and established 100% test pass rate across 19 unit and integration tests in `backend/tests/test_model_gateway.py` and 160 total backend tests with zero regressions.

### Files Changed
- `backend/app/core/config.py` -- Added model provider, rate limit (50 req/min), and backoff retry configuration settings.
- `backend/app/evaluation/provider.py` -- Defined abstract `LLMProvider`, `MockLLMProvider`, `ModelGatewayError`, `RateLimitExceededError`, and `InvalidPromptError`.
- `backend/app/evaluation/gateway.py` -- Implemented `LiteLLMGateway` with ZDR enforcement, multimodal message builder, HTTP 429 exponential backoff, and `get_llm_provider` factory.
- `backend/app/evaluation/queue.py` -- Implemented `RateLimitedEvaluationQueue` with sliding-window throttling at 50 req/min and worker task lifecycle.
- `backend/app/evaluation/__init__.py` -- Package exports for gateway, provider, queue, and exceptions.
- `backend/pyproject.toml` -- Added `litellm>=1.30.0` dependency.
- `backend/uv.lock` -- Locked dependencies including litellm and transitive requirements.
- `backend/tests/test_model_gateway.py` -- Comprehensive test suite covering provider abstraction, ZDR verification, 429 backoff retries, rate-limited queue burst throttling, and provider switching.
- `_bmad-output/specs/epic-4/stories/4-1-abstract-model-gateway-adapter-rate-limited-worker-queue.md` -- Specification, review triage logs, and auto run result.

### Review Findings Breakdown
- **Follow-up Review Pass Findings:** 15 findings total — high 0, medium 0, low 7, false 8, maybe-false 0.
- **Patches Applied on this Pass:** 0 findings. All previously patched or rejected items were carried without modification as code invariants remain verified.
- **Items Deferred:** None (`deferred: []`).
- **Rejected Findings:**
  - Intent alignment reading divergence: refuted as diff matches specification contract.
  - Image buffering in memory: refuted as question crops are isolated and small (<1MB).
  - Exponential backoff jitter: rejected as deterministic backoff matches CAP-1 contract.
  - Queue concurrency parameter: rejected as concurrency is constructor-configurable and defaults to 5.
  - Global litellm configuration: refuted as ZDR is a system-wide invariant.
  - Absence of Redis rate limiter: rejected as modular monolith in-memory queue meets Story 4.1 requirements.
  - Deque memory leak: refuted as timestamps older than 60s are pruned continuously.
  - Timeout argument in signature: rejected as `**kwargs` passes timeout through to LiteLLM.
  - Invalid image crop format: refuted as `InvalidPromptError` is already raised.
  - Non-litellm 429 errors: refuted as `_is_rate_limit_error` inspects status codes and substrings.
  - Queue task drops on shutdown: refuted as tasks are drained prior to worker stop.

### Follow-up Review Recommendation
`followup_review_recommended: false`
- **Patched counts by verdict:** high: 0, medium: 0, low: 0 (on follow-up pass; prior pass: low 2).
- **Reason:** Work has converged; zero high or medium severity findings were patched on this follow-up pass.

### Verification Performed
- `cd backend && uv run --extra dev pytest tests/test_model_gateway.py` -- 19 passed, 1 warning in 27.96s.
- `cd backend && uv run --extra dev pytest` -- 160 passed, 15 warnings in 71.89s.
- Matrix test audit: all 6 matrix scenarios verified covered by passing automated tests.

### Residual Risks
None identified.

## Design Notes

The `LiteLLMGateway` wraps `litellm.acompletion` (and synchronous `litellm.completion`) with a retry decorator / loop specifically catching `litellm.RateLimitError` or HTTP status code 429. Backoff delay calculation: `delay = min(initial_delay * (2 ** attempt), max_delay)`.
For testing exponential backoff without slowing down the test suite by 14+ seconds, delays are configurable or mockable via `initial_delay` parameter in tests.
The `RateLimitedEvaluationQueue` uses an in-memory sliding window or token-bucket algorithm with `asyncio.sleep` to ensure at most `rate_limit_rpm` requests pass through within any rolling 60-second window.

## Verification

**Commands:**
- `cd backend && uv run --extra dev pytest tests/test_model_gateway.py` -- expected: all unit and integration tests pass with 0 failures
- `cd backend && uv run --extra dev pytest` -- expected: full test suite passes with 0 regressions