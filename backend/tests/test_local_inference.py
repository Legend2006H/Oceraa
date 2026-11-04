import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch
import httpx
import pytest

from app.core.config import settings
from app.evaluation import (
    AirGappedEgressError,
    InvalidPromptError,
    LLMProvider,
    LiteLLMGateway,
    LocalInferenceConnectionError,
    LocalInferenceProvider,
    MockLLMProvider,
    ModelGatewayError,
    RateLimitExceededError,
    get_llm_provider,
)
from app.evaluation.provider import normalize_endpoint


# =====================================================================
# 1. Endpoint Normalization & Validation Tests
# =====================================================================

def test_endpoint_normalization_standard_base_url():
    """Verify endpoint without trailing path normalizes to canonical /v1/chat/completions."""
    assert normalize_endpoint("http://localhost:8000") == "http://localhost:8000/v1/chat/completions"
    assert normalize_endpoint("http://localhost:8000/") == "http://localhost:8000/v1/chat/completions"


def test_endpoint_normalization_with_v1():
    """Verify endpoint with /v1 normalizes to /v1/chat/completions."""
    assert normalize_endpoint("http://localhost:8000/v1") == "http://localhost:8000/v1/chat/completions"
    assert normalize_endpoint("http://localhost:8000/v1/") == "http://localhost:8000/v1/chat/completions"


def test_endpoint_normalization_canonical_and_chat_completions():
    """Verify already canonical endpoint or /chat/completions is preserved."""
    assert (
        normalize_endpoint("http://localhost:8000/v1/chat/completions")
        == "http://localhost:8000/v1/chat/completions"
    )
    assert (
        normalize_endpoint("http://localhost:8000/chat/completions")
        == "http://localhost:8000/chat/completions"
    )


def test_endpoint_normalization_https_and_custom_prefix():
    """Verify https scheme and custom path prefixes are preserved."""
    assert (
        normalize_endpoint("https://vllm.campus.internal:8443/cluster")
        == "https://vllm.campus.internal:8443/cluster/v1/chat/completions"
    )


def test_endpoint_validation_missing_scheme():
    """Verify endpoint without http/https scheme raises ValueError."""
    with pytest.raises(ValueError, match="missing 'http' or 'https' scheme"):
        normalize_endpoint("localhost:8000")
    with pytest.raises(ValueError, match="missing 'http' or 'https' scheme"):
        normalize_endpoint("ftp://localhost:8000")


def test_endpoint_validation_empty_or_none():
    """Verify empty or None endpoint raises ValueError."""
    with pytest.raises(ValueError, match="cannot be empty"):
        normalize_endpoint("")
    with pytest.raises(ValueError, match="cannot be empty"):
        normalize_endpoint("   ")
    with pytest.raises(ValueError, match="cannot be empty"):
        normalize_endpoint(None)  # type: ignore


# =====================================================================
# 2. Multimodal Message Formatting Tests
# =====================================================================

def test_multimodal_formatting_text_only():
    provider = LocalInferenceProvider(endpoint="http://localhost:8000")
    messages = provider.build_multimodal_messages("Evaluate question 2")
    assert len(messages) == 1
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "Evaluate question 2"

    dict_prompt = {"question": 2, "rubric": "Rubric details"}
    messages_dict = provider.build_multimodal_messages(dict_prompt)
    assert len(messages_dict) == 1
    assert "Rubric details" in messages_dict[0]["content"]


def test_multimodal_formatting_with_image_crops_urls_and_bytes():
    provider = LocalInferenceProvider(endpoint="http://localhost:8000")
    crops = [
        "https://local-s3.campus/crops/page1.jpg",
        b"\xff\xd8\xff\xe0mock_jpeg_bytes",
    ]
    messages = provider.build_multimodal_messages("Score answer", image_crops=crops)
    assert len(messages) == 1
    content = messages[0]["content"]
    assert isinstance(content, list)
    assert len(content) == 3

    # Part 1: Text
    assert content[0]["type"] == "text"
    assert content[0]["text"] == "Score answer"

    # Part 2: URL
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"] == "https://local-s3.campus/crops/page1.jpg"

    # Part 3: Base64 data URI
    assert content[2]["type"] == "image_url"
    assert content[2]["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_multimodal_formatting_invalid_prompt():
    provider = LocalInferenceProvider(endpoint="http://localhost:8000")
    with pytest.raises(InvalidPromptError, match="cannot be empty or None"):
        provider.build_multimodal_messages("")
    with pytest.raises(InvalidPromptError, match="cannot be empty or None"):
        provider.build_multimodal_messages("   ")
    with pytest.raises(InvalidPromptError, match="cannot be empty or None"):
        provider.build_multimodal_messages(None)  # type: ignore


def test_multimodal_formatting_unsupported_crop_type():
    provider = LocalInferenceProvider(endpoint="http://localhost:8000")
    with pytest.raises(InvalidPromptError, match="Unsupported image crop type"):
        provider.build_multimodal_messages("Prompt", image_crops=[9999])  # type: ignore


# =====================================================================
# 3. Successful Local Inference Tests
# =====================================================================

@pytest.mark.asyncio
async def test_successful_local_inference_json_response():
    """Verify local inference sends correct OpenAI payload and parses JSON result."""
    provider = LocalInferenceProvider(
        endpoint="http://localhost:8000",
        model="Qwen/Qwen2-VL-7B-Instruct",
        api_key="sk-local-test",
    )
    assert provider.provider_name == "local:Qwen/Qwen2-VL-7B-Instruct"
    assert isinstance(provider, LLMProvider)

    mock_client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({"criterion_id": "c1", "awarded_marks": 4.0})
                }
            }
        ]
    }
    mock_client.post.return_value = mock_response
    provider._client = mock_client

    result = await provider.evaluate_question_chunk(
        prompt="Rate question 1",
        image_crops=["https://internal/q1.jpg"],
        temperature=0.2,
    )

    assert result == {"criterion_id": "c1", "awarded_marks": 4.0}
    mock_client.post.assert_called_once()
    post_url, post_kwargs = mock_client.post.call_args[0][0], mock_client.post.call_args[1]
    assert post_url == "http://localhost:8000/v1/chat/completions"
    assert post_kwargs["headers"]["Authorization"] == "Bearer sk-local-test"
    assert post_kwargs["headers"]["X-Zero-Data-Retention"] == "true"
    assert post_kwargs["json"]["model"] == "Qwen/Qwen2-VL-7B-Instruct"
    assert post_kwargs["json"]["temperature"] == 0.2


@pytest.mark.asyncio
async def test_successful_local_inference_markdown_wrapped_json():
    """Verify markdown wrapped JSON response is cleanly parsed."""
    provider = LocalInferenceProvider(endpoint="http://localhost:8000")
    mock_client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": "```json\n{\"awarded_marks\": 3.5, \"reasoning\": \"Solid answer\"}\n```"
                }
            }
        ]
    }
    mock_client.post.return_value = mock_response
    provider._client = mock_client

    result = await provider.evaluate_question_chunk(prompt="Rate question 1")
    assert result == {"awarded_marks": 3.5, "reasoning": "Solid answer"}


def test_synchronous_execution_wrapper():
    """Verify evaluate_question_chunk_sync executes synchronously matching LLMProvider contract."""
    provider = LocalInferenceProvider(endpoint="http://localhost:8000")
    mock_client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "choices": [{"message": {"content": "Sync evaluation passed"}}]
    }
    mock_client.post.return_value = mock_response
    provider._client = mock_client

    result = provider.evaluate_question_chunk_sync(prompt="Sync test")
    assert result == "Sync evaluation passed"


# =====================================================================
# 4. HTTP 429 Rate Limiting & Retry Tests
# =====================================================================

@pytest.mark.asyncio
async def test_http_429_transient_retry_success():
    """Verify transient HTTP 429 retries with exponential backoff and succeeds."""
    mock_sleep = AsyncMock()
    provider = LocalInferenceProvider(
        endpoint="http://localhost:8000",
        max_retries=3,
        initial_delay=1.0,
        sleep_fn=mock_sleep,
    )

    resp_429 = MagicMock()
    resp_429.status_code = 429
    resp_429.text = "Too Many Requests"

    resp_200 = MagicMock()
    resp_200.status_code = 200
    resp_200.json.return_value = {
        "choices": [{"message": {"content": '{"status": "ok"}'}}]
    }

    mock_client = AsyncMock()
    mock_client.post.side_effect = [resp_429, resp_429, resp_200]
    provider._client = mock_client

    result = await provider.evaluate_question_chunk(prompt="Retry test")
    assert result == {"status": "ok"}
    assert mock_client.post.call_count == 3
    assert mock_sleep.call_count == 2
    mock_sleep.assert_any_call(1.0)
    mock_sleep.assert_any_call(2.0)


@pytest.mark.asyncio
async def test_http_429_exhausted_retries_raises_rate_limit_exceeded():
    """Verify exhausting maximum retries on HTTP 429 raises RateLimitExceededError."""
    mock_sleep = AsyncMock()
    provider = LocalInferenceProvider(
        endpoint="http://localhost:8000",
        max_retries=2,
        initial_delay=0.5,
        sleep_fn=mock_sleep,
    )

    resp_429 = MagicMock()
    resp_429.status_code = 429
    resp_429.text = "Rate limited"

    mock_client = AsyncMock()
    mock_client.post.return_value = resp_429
    provider._client = mock_client

    with pytest.raises(RateLimitExceededError) as exc_info:
        await provider.evaluate_question_chunk(prompt="Rate limit exhaustion")

    assert exc_info.value.attempts == 2
    assert "rate limit exceeded" in str(exc_info.value).lower()


# =====================================================================
# 5. Air-Gapped Zero-Egress Protection Tests
# =====================================================================

@pytest.mark.asyncio
async def test_air_gapped_disallowance_on_connection_failure():
    """
    Verify that when allow_fallback=False (air-gapped default),
    connection failure raises LocalInferenceConnectionError and zero cloud egress occurs.
    """
    provider = LocalInferenceProvider(
        endpoint="http://localhost:8000",
        allow_fallback=False,
    )

    mock_client = AsyncMock()
    mock_client.post.side_effect = httpx.ConnectError("Failed to connect to on-prem server")
    provider._client = mock_client

    with patch("litellm.acompletion") as mock_litellm:
        with pytest.raises(LocalInferenceConnectionError) as exc_info:
            await provider.evaluate_question_chunk(prompt="Zero egress test")

        assert "connection failed" in str(exc_info.value).lower()
        assert exc_info.value.endpoint == "http://localhost:8000/v1/chat/completions"
        mock_litellm.assert_not_called()


@pytest.mark.asyncio
async def test_air_gapped_cloud_model_request_raises_air_gapped_egress_error():
    """
    Verify that requesting an external cloud model when LOCAL_INFERENCE_ENDPOINT is set
    and allow_fallback=False raises AirGappedEgressError.
    """
    with patch.object(settings, "LOCAL_INFERENCE_ENDPOINT", "http://localhost:8000"):
        with patch.object(settings, "LOCAL_INFERENCE_ALLOW_FALLBACK", False):
            # Attempt to request public cloud model
            with pytest.raises(AirGappedEgressError) as exc_info:
                get_llm_provider(model="gpt-4o")
            assert "disallowed under air-gapped isolation" in str(exc_info.value)

            with pytest.raises(AirGappedEgressError):
                get_llm_provider(model="gemini/gemini-1.5-pro")

            with pytest.raises(AirGappedEgressError):
                get_llm_provider(model="claude-3-5-sonnet")


# =====================================================================
# 6. Permitted Fallback Execution & Misconfiguration Tests
# =====================================================================

@pytest.mark.asyncio
async def test_permitted_fallback_on_connection_failure():
    """
    Verify that when allow_fallback=True and fallback_provider is configured,
    local connection failure smoothly delegates to fallback provider.
    """
    fallback = MockLLMProvider(
        provider_name="mock-fallback",
        default_response={"fallback_result": "rescued_by_fallback"},
    )
    provider = LocalInferenceProvider(
        endpoint="http://localhost:8000",
        allow_fallback=True,
        fallback_provider=fallback,
    )

    mock_client = AsyncMock()
    mock_client.post.side_effect = httpx.ConnectTimeout("Local vLLM timed out")
    provider._client = mock_client

    result = await provider.evaluate_question_chunk(prompt="Fallback test")
    assert result == {"fallback_result": "rescued_by_fallback"}
    assert len(fallback.calls) == 1
    assert fallback.calls[0]["prompt"] == "Fallback test"


@pytest.mark.asyncio
async def test_permitted_fallback_on_http_500_server_error():
    """Verify that HTTP 500 on local server delegates to fallback provider when permitted."""
    fallback = MockLLMProvider(
        provider_name="mock-fallback",
        default_response={"status": "fallback_ok"},
    )
    provider = LocalInferenceProvider(
        endpoint="http://localhost:8000",
        allow_fallback=True,
        fallback_provider=fallback,
    )

    mock_client = AsyncMock()
    mock_500 = MagicMock()
    mock_500.status_code = 500
    mock_500.text = "Internal Server Error in vLLM worker"
    mock_500.request = MagicMock()
    mock_client.post.return_value = mock_500
    provider._client = mock_client

    result = await provider.evaluate_question_chunk(prompt="500 fallback test")
    assert result == {"status": "fallback_ok"}
    assert len(fallback.calls) == 1


@pytest.mark.asyncio
async def test_fallback_misconfiguration_raises_model_gateway_error():
    """
    Verify that when allow_fallback=True but fallback_provider is None,
    failure raises ModelGatewayError detailing the misconfiguration.
    """
    provider = LocalInferenceProvider(
        endpoint="http://localhost:8000",
        allow_fallback=True,
        fallback_provider=None,
    )

    mock_client = AsyncMock()
    mock_client.post.side_effect = httpx.ConnectError("Connection refused")
    provider._client = mock_client

    with pytest.raises(ModelGatewayError, match="no fallback_provider is configured"):
        await provider.evaluate_question_chunk(prompt="Misconfigured fallback test")


# =====================================================================
# 7. Health Check Ping Tests
# =====================================================================

@pytest.mark.asyncio
async def test_health_check_success():
    """Verify check_health returns True when endpoint responds with HTTP 200."""
    provider = LocalInferenceProvider(endpoint="http://localhost:8000")
    mock_client = AsyncMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_client.get.return_value = mock_response
    provider._client = mock_client

    assert await provider.check_health() is True
    assert provider.check_health_sync() is True


@pytest.mark.asyncio
async def test_health_check_failure_returns_false_non_throwing():
    """Verify check_health returns False cleanly on connection error or timeout."""
    provider = LocalInferenceProvider(endpoint="http://localhost:8000")
    mock_client = AsyncMock()
    mock_client.get.side_effect = httpx.ConnectError("Cannot reach vLLM")
    provider._client = mock_client

    assert await provider.check_health() is False
    assert provider.check_health_sync() is False


# =====================================================================
# 8. Dynamic Gateway Switching via get_llm_provider Tests
# =====================================================================

def test_get_llm_provider_switches_to_local_when_endpoint_configured():
    """Verify get_llm_provider returns LocalInferenceProvider when LOCAL_INFERENCE_ENDPOINT is set."""
    with patch.object(settings, "LOCAL_INFERENCE_ENDPOINT", "http://localhost:8000"):
        with patch.object(settings, "LOCAL_INFERENCE_MODEL", "Qwen/Qwen2-VL-7B-Instruct"):
            provider = get_llm_provider()
            assert isinstance(provider, LocalInferenceProvider)
            assert provider.endpoint == "http://localhost:8000/v1/chat/completions"
            assert provider.model == "Qwen/Qwen2-VL-7B-Instruct"
            assert provider.allow_fallback is False


def test_get_llm_provider_with_explicit_endpoint_argument():
    """Verify passing endpoint explicitly instantiates LocalInferenceProvider."""
    provider = get_llm_provider(
        endpoint="http://192.168.1.100:8000",
        model="Qwen/Qwen2-VL-7B-Instruct",
    )
    assert isinstance(provider, LocalInferenceProvider)
    assert provider.endpoint == "http://192.168.1.100:8000/v1/chat/completions"


def test_get_llm_provider_default_cloud_fallback_when_unset():
    """Verify default returns LiteLLMGateway when LOCAL_INFERENCE_ENDPOINT is unset."""
    with patch.object(settings, "LOCAL_INFERENCE_ENDPOINT", None):
        provider = get_llm_provider()
        assert not isinstance(provider, LocalInferenceProvider)
        assert provider.provider_name.startswith("litellm:")


def test_get_llm_provider_mock_preservation():
    """Verify model='mock' always returns MockLLMProvider regardless of local endpoint configuration."""
    with patch.object(settings, "LOCAL_INFERENCE_ENDPOINT", "http://localhost:8000"):
        provider = get_llm_provider(model="mock")
        assert isinstance(provider, MockLLMProvider)


def test_get_llm_provider_cloud_model_with_allowed_fallback():
    """Verify get_llm_provider(model='gpt-4o', allow_fallback=True) returns LocalInferenceProvider with LiteLLMGateway fallback."""
    with patch.object(settings, "LOCAL_INFERENCE_ENDPOINT", "http://localhost:8000"):
        provider = get_llm_provider(model="gpt-4o", allow_fallback=True)
        assert isinstance(provider, LocalInferenceProvider)
        assert provider.allow_fallback is True
        assert isinstance(provider.fallback_provider, LiteLLMGateway)
        assert provider.fallback_provider.model == "gpt-4o"


def test_endpoint_normalization_preserves_query_and_params():
    """Verify URL query parameters are preserved during endpoint normalization."""
    assert (
        normalize_endpoint("http://localhost:8000?auth=token123")
        == "http://localhost:8000/v1/chat/completions?auth=token123"
    )


@pytest.mark.asyncio
async def test_check_health_preserves_path_prefix():
    """Verify check_health preserves path prefixes when determining default health URL."""
    provider = LocalInferenceProvider(endpoint="https://cluster.internal:8000/subpath")
    mock_client = AsyncMock()
    mock_resp = MagicMock(status_code=200)
    mock_client.get.return_value = mock_resp
    assert await provider.check_health(client=mock_client) is True
    mock_client.get.assert_called_once_with("https://cluster.internal:8000/subpath/health")


def test_local_inference_provider_accepts_extra_kwargs():
    """Verify LocalInferenceProvider does not raise TypeError when given additional keyword arguments."""
    provider = LocalInferenceProvider(
        endpoint="http://localhost:8000", custom_flag=True, extra_param="test"
    )
    assert provider.extra_kwargs.get("custom_flag") is True
    assert provider.extra_kwargs.get("extra_param") == "test"


@pytest.mark.asyncio
async def test_malformed_json_response_raises_model_gateway_error():
    """Verify malformed JSON responses raise ModelGatewayError with descriptive message."""
    provider = LocalInferenceProvider(endpoint="http://localhost:8000")
    mock_client = AsyncMock()
    mock_resp = MagicMock(status_code=200)
    mock_resp.json.side_effect = ValueError("Invalid JSON string")
    mock_client.post.return_value = mock_resp
    provider._client = mock_client
    with pytest.raises(ModelGatewayError, match="Failed to decode JSON"):
        await provider.evaluate_question_chunk(prompt="Test")


@pytest.mark.asyncio
async def test_rate_limit_exhausted_delegates_to_fallback_when_allowed():
    """Verify exhausted 429 retries delegate to fallback provider when allow_fallback=True."""
    fallback = MockLLMProvider(default_response={"status": "rescued_after_429"})
    mock_sleep = AsyncMock()
    provider = LocalInferenceProvider(
        endpoint="http://localhost:8000",
        allow_fallback=True,
        fallback_provider=fallback,
        max_retries=1,
        sleep_fn=mock_sleep,
    )
    mock_client = AsyncMock()
    resp_429 = MagicMock(status_code=429, text="Rate limited")
    mock_client.post.return_value = resp_429
    provider._client = mock_client

    result = await provider.evaluate_question_chunk(prompt="Retry fallback")
    assert result == {"status": "rescued_after_429"}
    assert len(fallback.calls) == 1

