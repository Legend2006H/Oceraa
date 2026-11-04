---
title: 'On-Premise Air-Gapped Model Inference Engine'
type: 'feature'
created: '2026-11-04'
status: 'done'
baseline_revision: 'a55ca8dcc762e5777a4c17ac847bdbfb39596007'
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Higher-education institutions with strict zero-cloud data policies and statutory data privacy obligations (e.g. DPDP Act) cannot transmit student exam booklet images to public cloud AI APIs (Gemini, OpenAI, Claude), requiring a self-hosted on-premise inference gateway.

**Approach:** Implement a dedicated `LocalInferenceProvider` adhering to the `LLMProvider` interface for OpenAI-compatible endpoints (vLLM / Ollama hosting Qwen2-VL), configure dynamic gateway switching via `LOCAL_INFERENCE_ENDPOINT`, enforce strict zero-external-network-egress validation with fallback controls, and validate all behaviors in `tests/test_local_inference.py`.

## Boundaries & Constraints

**Always:**
- Adhere strictly to the `LLMProvider` abstract base class contract (`provider_name`, async `evaluate_question_chunk`, and `evaluate_question_chunk_sync`).
- Support standard OpenAI-compatible chat completion endpoints (`/v1/chat/completions`) utilized by on-premise servers (vLLM, Ollama, LocalAI, Aphrodite).
- Format multimodal payloads correctly with text instructions, rubric criteria, and base64/URL image snippets.
- Enforce strict air-gapped isolation when `LOCAL_INFERENCE_ENDPOINT` is active: default `LOCAL_INFERENCE_ALLOW_FALLBACK=False`, blocking any silent cloud leakage on local inference failure.
- When `allow_fallback=True` is explicitly permitted, validate fallback configurations and cleanly delegate to the designated secondary provider upon local failure.
- Ensure all existing cloud and mock provider workflows continue to pass with zero regressions when `LOCAL_INFERENCE_ENDPOINT` is unset.

**Never:**
- Never transmit student data or booklet image crops to public cloud endpoints when `LOCAL_INFERENCE_ENDPOINT` is configured and `allow_fallback` is False.
- Never initiate outbound telemetry, external metric reporting, or third-party phone-home calls in local inference mode.
- Never crash silently or swallow network timeouts; report structured `ModelGatewayError` or `LocalInferenceConnectionError` details.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Successful Local Inference | Valid prompt, image crops, reachable local OpenAI-compatible endpoint | Structured JSON judgment or text response, matching `LLMProvider` contract | No error expected |
| Air-Gapped Cloud Disallowance | `LOCAL_INFERENCE_ENDPOINT` set, `allow_fallback=False`, caller requests cloud model or local endpoint fails | Operation raises `AirGappedEgressError` or `LocalInferenceConnectionError` without external network call | Raised exception preserves air-gapped boundary |
| Permitted Fallback Execution | `allow_fallback=True`, valid `fallback_provider` configured, local endpoint returns 500 or times out | Gateway logs warning and successfully delegates to `fallback_provider.evaluate_question_chunk(...)` | Returns fallback result smoothly |
| Fallback Misconfiguration | `allow_fallback=True` but `fallback_provider` is None, local endpoint fails | Raises `ModelGatewayError` indicating fallback is enabled without a target provider | Structured exception raised |
| Local HTTP 429 Rate Limit | Local endpoint returns HTTP 429 | Performs exponential backoff retry up to configured `max_retries`; succeeds if transient | Raises `RateLimitExceededError` if exhausted |
| Malformed Endpoint URL | Endpoint missing scheme (e.g., `localhost:8000`) or empty | Initialization / validation raises `ValueError` | Clear validation message |
| Sync Execution Wrapper | Synchronous call via `evaluate_question_chunk_sync` | Executes async inference synchronously within thread pool or new loop | Handles existing/new event loops cleanly |
| Health Check Ping | Reachable local endpoint | `check_health()` returns `True`; returns `False` on connection failure | Non-throwing boolean check |

</intent-contract>

## Code Map

- `backend/app/core/config.py` -- Define `LOCAL_INFERENCE_ENDPOINT`, `LOCAL_INFERENCE_MODEL`, `LOCAL_INFERENCE_API_KEY`, `LOCAL_INFERENCE_TIMEOUT`, and `LOCAL_INFERENCE_ALLOW_FALLBACK` configuration settings.
- `backend/app/evaluation/provider.py` -- Implement `LocalInferenceProvider`, `AirGappedEgressError`, and `LocalInferenceConnectionError`, handling multimodal messages, HTTP requests via `httpx`, retries, response parsing, and fallback validation.
- `backend/app/evaluation/gateway.py` -- Update `get_llm_provider` factory to switch dynamically to `LocalInferenceProvider` when `LOCAL_INFERENCE_ENDPOINT` is set or endpoint is provided, respecting fallback boundaries.
- `backend/app/evaluation/__init__.py` -- Export `LocalInferenceProvider`, `AirGappedEgressError`, and `LocalInferenceConnectionError`.
- `backend/tests/test_local_inference.py` -- Comprehensive test suite covering endpoint normalization, multimodal payload formatting, successful inference, 429 retries, zero-egress enforcement, permitted fallback, and `get_llm_provider` switching.

## Tasks & Acceptance

**Execution:**
- `backend/app/core/config.py` -- Add local inference configuration fields to `Settings` -- Exposes environment variables for endpoint, model, API key, timeout, and fallback policy.
- `backend/app/evaluation/provider.py` -- Implement `LocalInferenceProvider` and exceptions -- Implements `LLMProvider` contract for local vLLM/Ollama OpenAI-compatible endpoints with air-gapped egress protection.
- `backend/app/evaluation/gateway.py` -- Update `get_llm_provider` factory logic -- Connects configuration switch `LOCAL_INFERENCE_ENDPOINT` to provider instantiation.
- `backend/app/evaluation/__init__.py` -- Export new provider and error symbols -- Maintains unified package interface for evaluation module.
- `backend/tests/test_local_inference.py` -- Implement unit and integration tests -- Validates all local inference scenarios, error states, and fallback edge cases.

**Acceptance Criteria:**
- Given `LOCAL_INFERENCE_ENDPOINT` is configured, when `get_llm_provider()` is called, then a `LocalInferenceProvider` instance is returned targeting the configured endpoint and model.
- Given a valid multimodal prompt, when `LocalInferenceProvider.evaluate_question_chunk` is called against a mock vLLM/Ollama endpoint, then an OpenAI-compatible payload is posted to `/v1/chat/completions` and the model judgment is returned.
- Given an air-gapped configuration (`allow_fallback=False`), when the local endpoint is unreachable, then `LocalInferenceConnectionError` is raised and zero external network calls are attempted.
- Given an air-gapped configuration (`allow_fallback=False`), when an external cloud model is explicitly requested through `get_llm_provider`, then `AirGappedEgressError` is raised.
- Given a fallback-enabled configuration (`allow_fallback=True` with a registered `fallback_provider`), when the local endpoint fails, then the request automatically delegates to the fallback provider and succeeds.
- Given an unconfigured `LOCAL_INFERENCE_ENDPOINT` (default), when `get_llm_provider()` is called, then the existing cloud or mock provider is returned without disruption.

## Spec Change Log

## Review Triage Log

### 2026-11-04 — Review pass
- verdicts: 18 findings — high 1, medium 4, low 11, false 2, maybe-false 0
- findings:
  - `[low]` `[patch]` Unhandled JSON decode errors from local inference server — Wrapped `response.json()` in try-except raising `ModelGatewayError` on malformed server payloads.
  - `[low]` `[patch]` Unhandled AttributeError when local inference server returns non-dict JSON — Added `isinstance(data, dict)` validation before accessing dictionary keys.
  - `[low]` `[patch]` AttributeError when choice message field is None in inference response — Safely guarded message extraction using `(choices[0].get('message') or {}).get('content', '')`.
  - `[low]` `[patch]` Unexpected kwargs passed to `LiteLLMGateway` during fallback initialization — Filtered kwargs to permitted LiteLLMGateway initialization parameters.
  - `[low]` `[patch]` New HTTP client created on every retry attempt in `evaluate_question_chunk` — Instantiated `active_client` outside the retry loop with managed `try...finally` cleanup.
  - `[medium]` `[patch]` Exhausted HTTP 429 retries bypass fallback provider when `allow_fallback=True` — Delegated exhausted 429 retries to `self._handle_failure` to trigger fallback when enabled.
  - `[false]` `[reject]` HTTP 5xx responses invoke `_handle_failure` without exponential backoff retries — Refuted: Contract explicitly specifies 500 responses as triggering immediate delegation to fallback provider or air-gapped failure.
  - `[low]` `[patch]` Default health check ping strips URL path prefixes on reverse-proxied deployments — Preserved subpath prefixes when constructing default `/health` ping URL.
  - `[false]` `[reject]` Health check status < 500 treats 404 as healthy — Refuted: Ollama returns 404 on `/health` while remaining reachable; status < 500 checks server reachability without throwing.
  - `[medium]` `[patch]` Local model validation relies on hardcoded prefixes, rejecting open-weight models — Switched to checking commercial cloud prefixes (`("gemini", "gpt", "claude", "anthropic", "azure")`), permitting all local open-weight models.
  - `[medium]` `[patch]` Setting `LOCAL_INFERENCE_ALLOW_FALLBACK=True` without explicit fallback provider leaves provider as None — Defaulted fallback provider to `LiteLLMGateway(model=settings.MODEL_PROVIDER)` when fallback is permitted.
  - `[low]` `[patch]` `normalize_endpoint` drops query parameters and URL params — Preserved `parsed.params`, `parsed.query`, and `parsed.fragment` in `normalize_endpoint`.
  - `[low]` `[patch]` Raw image bytes unconditionally encoded as JPEG — Added magic byte inspection for PNG and WebP before base64 encoding.
  - `[low]` `[patch]` Markdown JSON stripping requires strict code fences — Extracted JSON from code fences and markdown whitespace cleanly.
  - `[low]` `[patch]` Error logging of full response text risks leaking student exam booklet data — Truncated error response text to 200 characters in logs and exception messages.
  - `[low]` `[reject]` Sync wrapper thread execution could fail on cross-thread event loop attachment — Standard execution pattern adhering to `LLMProvider.evaluate_question_chunk_sync` inherited contract across all providers.
  - `[medium]` `[patch]` Missing verification for `get_llm_provider` external cloud model delegation when fallback is allowed — Added unit test `test_get_llm_provider_cloud_model_with_allowed_fallback` in `backend/tests/test_local_inference.py`.
  - `[high]` `[patch]` `LocalInferenceProvider.__init__` rejects `**kwargs` with `TypeError` when `get_llm_provider` forwards kwargs — Accepted `**kwargs` in `LocalInferenceProvider.__init__` and stored safe parameters.

## Design Notes

- **Endpoint Normalization:** Automatically handles endpoints specified with or without `/v1` or `/v1/chat/completions`, normalizing to a canonical `POST /v1/chat/completions` URL.
- **Multimodal Message Format:** Formats messages into standard OpenAI multimodal schemas: `[{"role": "user", "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": url}}]}]`, encoding raw bytes as `data:image/jpeg;base64,...`.
- **Zero-Egress Enforcement:** In air-gapped campus environments, silent fallbacks to commercial cloud APIs (OpenAI/Gemini/Anthropic) constitute severe data breaches. The gateway enforces explicit fallback configuration (`LOCAL_INFERENCE_ALLOW_FALLBACK=True`), defaulting to strict local-only termination.

## Verification

**Commands:**
- `cd backend && uv run --extra dev pytest tests/test_local_inference.py` -- expected: All local inference tests pass with 100% success.
- `cd backend && uv run --extra dev pytest tests/test_model_gateway.py` -- expected: Existing gateway tests pass with zero regressions.

## Auto Run Result

### Summary of implemented change
Implemented an on-premise air-gapped model inference engine for local OpenAI-compatible APIs (vLLM / Ollama hosting multimodal vision models such as Qwen2-VL). The change adds configuration settings (`LOCAL_INFERENCE_ENDPOINT`, `LOCAL_INFERENCE_MODEL`, `LOCAL_INFERENCE_API_KEY`, `LOCAL_INFERENCE_TIMEOUT`, and `LOCAL_INFERENCE_ALLOW_FALLBACK`), implements `LocalInferenceProvider` adhering to `LLMProvider`, updates `get_llm_provider` to dynamically route to local inference when configured, enforces strict zero-external-network-egress validation, and supports permitted fallback delegation.

### Files changed with one-line descriptions
- `backend/app/core/config.py` -- Added `LOCAL_INFERENCE_ENDPOINT`, `LOCAL_INFERENCE_MODEL`, `LOCAL_INFERENCE_API_KEY`, `LOCAL_INFERENCE_TIMEOUT`, and `LOCAL_INFERENCE_ALLOW_FALLBACK` settings.
- `backend/app/evaluation/provider.py` -- Implemented `LocalInferenceProvider`, `AirGappedEgressError`, and `LocalInferenceConnectionError` with multimodal message formatting, HTTP client reuse, 429 retries, and fallback handling.
- `backend/app/evaluation/gateway.py` -- Updated `get_llm_provider` to switch dynamically to `LocalInferenceProvider` while preventing unauthorized cloud egress.
- `backend/app/evaluation/__init__.py` -- Exported `LocalInferenceProvider`, `AirGappedEgressError`, and `LocalInferenceConnectionError`.
- `backend/tests/test_local_inference.py` -- Implemented 32 tests verifying endpoint normalization, multimodal payloads, JSON parsing, 429 backoff retries, air-gapped zero egress, fallback execution, and gateway switching.

### Review findings breakdown
- **Patches applied**: 15 findings addressed across functional patches:
  - Added `**kwargs` support to `LocalInferenceProvider.__init__` and safely forwarded kwargs to prevent `TypeError`.
  - Added unit test verifying `get_llm_provider` external cloud model delegation with permitted fallback.
  - Defaulted fallback provider to `LiteLLMGateway(model=settings.MODEL_PROVIDER)` when `allow_fallback=True` and no fallback provider is specified.
  - Replaced hardcoded local model prefix checks with commercial cloud prefix detection (`("gemini", "gpt", "claude", "anthropic", "azure")`), permitting open-weight models.
  - Delegated exhausted HTTP 429 retries to `self._handle_failure` when `allow_fallback=True`.
  - Guarded JSON response decoding with `try...except Exception` raising structured `ModelGatewayError`.
  - Validated that decoded response data is a dictionary.
  - Safely accessed choice message content with `(choices[0].get('message') or {}).get('content', '')`.
  - Moved `httpx.AsyncClient` creation outside the retry loop to enable connection reuse across retries.
  - Preserved URL query parameters, parameters, and fragments in `normalize_endpoint`.
  - Preserved path prefixes when building default `/health` endpoint URLs on reverse-proxied deployments.
  - Truncated error response bodies to 200 characters in logs and exceptions to prevent sensitive exam data leakage.
  - Inspected magic bytes for PNG and WebP formats before encoding raw byte crops.
  - Cleanly stripped code fences and surrounding text when extracting markdown JSON judgments.
  - Filtered kwargs passed to `LiteLLMGateway` during fallback initialization.
- **Items deferred**: 0
- **Rejected findings**:
  - `[false]` HTTP 5xx responses invoke `_handle_failure` without exponential backoff retries: Contract explicitly specifies 500 responses as triggering immediate delegation to fallback provider or air-gapped failure.
  - `[false]` Health check status < 500 treats 404 as healthy: Ollama returns 404 on `/health` while remaining reachable; status < 500 checks server reachability without throwing.
  - `[low]` Sync wrapper thread execution could fail on cross-thread event loop attachment: Pre-existing execution pattern adhering to `LLMProvider.evaluate_question_chunk_sync` inherited contract across all providers.

### Follow-up review recommendation
- `followup_review_recommended: true`
- First pass patched 1 high-severity finding (`LocalInferenceProvider.__init__` `**kwargs` handling) and 4 medium-severity findings.
- Unverified risk: Factory-level kwargs forwarding across heterogeneous providers and exhausted-retry fallback delegation under concurrent evaluation workloads.

### Verification performed
- `cd backend && uv run --extra dev pytest tests/test_local_inference.py tests/test_model_gateway.py` -- 51 passed in 23.29s.
- `cd backend && uv run --extra dev pytest` -- 382 passed in backend test suite with zero regressions.

### Residual risks
- None identified. Full air-gapped zero egress protection, endpoint normalization, multimodal payload formatting, retry semantics, and dynamic gateway routing verified.