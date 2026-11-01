import asyncio
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

import litellm

from app.core.config import settings
from app.evaluation.gateway import LiteLLMGateway, enforce_zdr_configuration, get_llm_provider
from app.evaluation.provider import (
    InvalidPromptError,
    LLMProvider,
    MockLLMProvider,
    ModelGatewayError,
    RateLimitExceededError,
)
from app.evaluation.queue import RateLimitedEvaluationQueue


# =====================================================================
# 1. LLMProvider ABC Tests
# =====================================================================

def test_llm_provider_abc_cannot_be_instantiated():
    """Verify LLMProvider is an abstract base class that cannot be directly instantiated."""
    with pytest.raises(TypeError, match="Can't instantiate abstract class"):
        LLMProvider()  # type: ignore


def test_mock_llm_provider_implements_interface():
    """Verify MockLLMProvider properly adheres to LLMProvider contract."""
    mock = MockLLMProvider(provider_name="custom-mock")
    assert mock.provider_name == "custom-mock"
    assert isinstance(mock, LLMProvider)

    # Test sync wrapper
    response = mock.evaluate_question_chunk_sync(prompt="Test prompt", image_crops=None)
    assert "provisional_judgments" in response
    assert len(mock.calls) == 1


# =====================================================================
# 2. Zero-Data-Retention (ZDR) & Privacy Tests
# =====================================================================

def test_zdr_configuration_enforcement():
    """Verify LiteLLM enterprise Zero-Data-Retention flags are strictly applied."""
    enforce_zdr_configuration()

    assert litellm.telemetry is False
    assert litellm.drop_params is True
    assert litellm.turn_off_message_logging is True
    assert litellm.success_callback == []
    assert litellm.failure_callback == []


def test_litellm_gateway_zdr_initialization():
    """Verify LiteLLMGateway initializes with ZDR headers and settings."""
    gateway = LiteLLMGateway(model="gemini/gemini-1.5-pro")
    assert gateway.zdr_headers == {"X-Zero-Data-Retention": "true"}
    assert gateway.model == "gemini/gemini-1.5-pro"
    assert gateway.provider_name == "litellm:gemini/gemini-1.5-pro"
    assert litellm.telemetry is False
    assert litellm.drop_params is True


# =====================================================================
# 3. Multimodal Prompt & Message Formatting Tests
# =====================================================================

def test_build_messages_text_only_prompt():
    gateway = LiteLLMGateway(model="gpt-4o")

    # String prompt
    messages = gateway.build_multimodal_messages("Evaluate question 1")
    assert len(messages) == 1
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "Evaluate question 1"

    # Dict prompt
    dict_prompt = {"question": 1, "rubric": "Sample"}
    messages_dict = gateway.build_multimodal_messages(dict_prompt)
    assert len(messages_dict) == 1
    assert "question" in messages_dict[0]["content"]


def test_build_messages_with_image_crops_urls_and_bytes():
    gateway = LiteLLMGateway(model="gpt-4o")
    crops = [
        "https://s3.ap-south-1.amazonaws.com/crops/q1.jpg",
        b"\xff\xd8\xff\xe0mock_jpeg_bytes",
    ]

    messages = gateway.build_multimodal_messages("Score answer", image_crops=crops)
    assert len(messages) == 1
    content = messages[0]["content"]
    assert isinstance(content, list)
    assert len(content) == 3

    # Part 1: Text prompt
    assert content[0]["type"] == "text"
    assert content[0]["text"] == "Score answer"

    # Part 2: S3 URL
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"] == "https://s3.ap-south-1.amazonaws.com/crops/q1.jpg"

    # Part 3: Base64 data URI
    assert content[2]["type"] == "image_url"
    assert content[2]["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_build_messages_invalid_crop_type():
    gateway = LiteLLMGateway(model="gpt-4o")
    with pytest.raises(InvalidPromptError, match="Unsupported image crop type"):
        gateway.build_multimodal_messages("Prompt", image_crops=[12345])  # type: ignore


def test_build_messages_empty_or_none_prompt():
    gateway = LiteLLMGateway(model="gpt-4o")
    with pytest.raises(InvalidPromptError, match="Prompt cannot be empty or None"):
        gateway.build_multimodal_messages("")
    with pytest.raises(InvalidPromptError, match="Prompt cannot be empty or None"):
        gateway.build_multimodal_messages("   ")
    with pytest.raises(InvalidPromptError, match="Prompt cannot be empty or None"):
        gateway.build_multimodal_messages(None)  # type: ignore


# =====================================================================
# 4. HTTP 429 Exponential Backoff & Retry Tests
# =====================================================================

@pytest.mark.asyncio
async def test_successful_evaluation_parsing():
    """Verify gateway successfully extracts structured JSON response from LiteLLM."""
    gateway = LiteLLMGateway(model="gemini/gemini-1.5-pro")

    fake_resp = MagicMock()
    fake_resp.choices = [
        MagicMock(message=MagicMock(content='{"criterion_id": "c1", "awarded_marks": 2.5}'))
    ]

    with patch("litellm.acompletion", new=AsyncMock(return_value=fake_resp)) as mock_acompletion:
        result = await gateway.evaluate_question_chunk(prompt="Rate question 1")
        assert result == {"criterion_id": "c1", "awarded_marks": 2.5}

        # Verify ZDR headers passed
        mock_acompletion.assert_called_once()
        _, kwargs = mock_acompletion.call_args
        assert kwargs["extra_headers"]["X-Zero-Data-Retention"] == "true"


@pytest.mark.asyncio
async def test_transient_http_429_exponential_backoff_success():
    """
    Verify gateway catches HTTP 429, backs off exponentially (2s, 4s),
    and successfully recovers when subsequent attempt succeeds.
    """
    sleep_records = []

    async def mock_sleep(duration: float):
        sleep_records.append(duration)

    gateway = LiteLLMGateway(
        model="gpt-4o",
        initial_delay=2.0,
        max_delay=30.0,
        max_attempts=4,
        sleep_fn=mock_sleep,
    )

    rate_limit_error = litellm.RateLimitError(
        message="Rate limit exceeded. Please wait.",
        model="gpt-4o",
        llm_provider="openai",
    )

    success_resp = MagicMock()
    success_resp.choices = [
        MagicMock(message=MagicMock(content="Provisional Score: 4.0"))
    ]

    # Fails twice with 429, succeeds on 3rd attempt
    side_effects = [rate_limit_error, rate_limit_error, success_resp]

    with patch("litellm.acompletion", new=AsyncMock(side_effect=side_effects)):
        result = await gateway.evaluate_question_chunk("Evaluate Q1")
        assert result == "Provisional Score: 4.0"

    # Verify backoff delays: 2.0s on 1st retry, 4.0s on 2nd retry
    assert sleep_records == [2.0, 4.0]


@pytest.mark.asyncio
async def test_persistent_http_429_exhausts_retries_and_raises_error():
    """
    Verify gateway retries up to 4 times with exponential backoff (2s, 4s, 8s, 16s)
    and raises RateLimitExceededError marked as ERROR_RETRY_FAILED.
    """
    sleep_records = []

    async def mock_sleep(duration: float):
        sleep_records.append(duration)

    gateway = LiteLLMGateway(
        model="gpt-4o",
        initial_delay=2.0,
        max_delay=30.0,
        max_attempts=4,
        sleep_fn=mock_sleep,
    )

    rate_limit_error = litellm.RateLimitError(
        message="HTTP 429 Too Many Requests",
        model="gpt-4o",
        llm_provider="openai",
    )

    with patch("litellm.acompletion", new=AsyncMock(side_effect=rate_limit_error)):
        with pytest.raises(RateLimitExceededError) as exc_info:
            await gateway.evaluate_question_chunk("Evaluate Q1")

        assert exc_info.value.attempts == 4
        assert exc_info.value.error_code == "ERROR_RETRY_FAILED"

    # Delays for 4 retries: 2.0, 4.0, 8.0, 16.0
    assert sleep_records == [2.0, 4.0, 8.0, 16.0]


@pytest.mark.asyncio
async def test_non_429_error_does_not_retry():
    """Verify non-rate-limit errors fail immediately without retry backoff loop."""
    sleep_records = []

    async def mock_sleep(duration: float):
        sleep_records.append(duration)

    gateway = LiteLLMGateway(
        model="gpt-4o",
        sleep_fn=mock_sleep,
    )

    auth_error = litellm.AuthenticationError(
        message="Invalid API Key",
        model="gpt-4o",
        llm_provider="openai",
    )

    with patch("litellm.acompletion", new=AsyncMock(side_effect=auth_error)):
        with pytest.raises(ModelGatewayError, match="LiteLLMGateway invocation failed"):
            await gateway.evaluate_question_chunk("Prompt")

    # Did not sleep
    assert len(sleep_records) == 0


# =====================================================================
# 5. Pluggable Provider Factory & Dynamic Switching Tests
# =====================================================================

def test_get_llm_provider_switching():
    """Verify get_llm_provider supports runtime switching across models."""
    # Gemini
    p1 = get_llm_provider("gemini/gemini-1.5-pro")
    assert isinstance(p1, LiteLLMGateway)
    assert p1.model == "gemini/gemini-1.5-pro"

    # GPT-4o
    p2 = get_llm_provider("gpt-4o")
    assert isinstance(p2, LiteLLMGateway)
    assert p2.model == "gpt-4o"

    # Claude 3.5 Sonnet
    p3 = get_llm_provider("claude-3-5-sonnet")
    assert isinstance(p3, LiteLLMGateway)
    assert p3.model == "claude-3-5-sonnet"

    # Mock
    p4 = get_llm_provider("mock")
    assert isinstance(p4, MockLLMProvider)

    # Fallback to settings
    with patch.object(settings, "MODEL_PROVIDER", "gemini/gemini-1.5-pro"):
        p_default = get_llm_provider()
        assert isinstance(p_default, LiteLLMGateway)
        assert p_default.model == "gemini/gemini-1.5-pro"


def test_get_llm_provider_empty_model_raises_value_error():
    """Verify get_llm_provider rejects empty model strings."""
    with patch.object(settings, "MODEL_PROVIDER", ""):
        with pytest.raises(ValueError, match="No model provider specified"):
            get_llm_provider("")


def test_rate_limited_queue_invalid_rpm():
    """Verify queue rejects rate_limit_rpm <= 0."""
    with pytest.raises(ValueError, match="rate_limit_rpm must be greater than or equal to 1"):
        RateLimitedEvaluationQueue(rate_limit_rpm=0)
    with pytest.raises(ValueError, match="rate_limit_rpm must be greater than or equal to 1"):
        RateLimitedEvaluationQueue(rate_limit_rpm=-10)


# =====================================================================
# 6. Rate-Limited Worker Queue Tests (50 req/min Cap)
# =====================================================================

@pytest.mark.asyncio
async def test_rate_limited_queue_allows_up_to_rpm():
    """Verify 50 requests can proceed immediately in a fresh window."""
    current_time = [1000.0]

    def mock_time():
        return current_time[0]

    sleeps = []

    async def mock_sleep(duration: float):
        sleeps.append(duration)
        current_time[0] += duration

    queue = RateLimitedEvaluationQueue(
        rate_limit_rpm=50,
        time_fn=mock_time,
        sleep_fn=mock_sleep,
    )

    # 50 permits should be granted with 0 sleep
    for _ in range(50):
        slept = await queue.acquire_permit()
        assert slept == 0.0

    assert queue.get_recent_dispatch_count() == 50
    assert len(sleeps) == 0


@pytest.mark.asyncio
async def test_rate_limited_queue_throttles_burst_exceeding_rpm():
    """
    Verify requests beyond 50 req/min are throttled until the rolling 60s
    window advances.
    """
    current_time = [1000.0]

    def mock_time():
        return current_time[0]

    sleeps = []

    async def mock_sleep(duration: float):
        sleeps.append(duration)
        current_time[0] += duration

    queue = RateLimitedEvaluationQueue(
        rate_limit_rpm=50,
        time_fn=mock_time,
        sleep_fn=mock_sleep,
    )

    # Dispatch 50 requests staggered by 0.5s (t=1000.0 to t=1024.5)
    for _ in range(50):
        await queue.acquire_permit()
        current_time[0] += 0.5

    assert len(sleeps) == 0
    assert queue.get_recent_dispatch_count() == 50

    # Request 51: current_time is 1025.0, oldest dispatch is at 1000.0.
    # Must wait until t=1060.001 (approx 35s wait)
    slept_51 = await queue.acquire_permit()
    assert slept_51 >= 35.0
    assert current_time[0] >= 1060.0
    assert len(sleeps) == 1

    # At t=1060.001, oldest dispatch at 1000.0 dropped, but second dispatch at 1000.5 is still within window
    # So count is 50 again
    assert queue.get_recent_dispatch_count() == 50


@pytest.mark.asyncio
async def test_rate_limited_queue_submit_and_drain():
    """Verify task submission, execution, and draining through the queue."""
    current_time = [100.0]

    def mock_time():
        return current_time[0]

    async def mock_sleep(duration: float):
        current_time[0] += duration

    queue = RateLimitedEvaluationQueue(
        rate_limit_rpm=10,
        time_fn=mock_time,
        sleep_fn=mock_sleep,
    )

    async def sample_task(x: int) -> int:
        return x * 2

    futures = []
    for i in range(5):
        fut = queue.submit(sample_task, i)
        futures.append(fut)

    results = await asyncio.gather(*futures)
    assert results == [0, 2, 4, 6, 8]
    assert queue.total_processed == 5

    await queue.drain()
    await queue.stop_workers()


@pytest.mark.asyncio
async def test_rate_limited_queue_execute_direct():
    """Verify direct execute helper respects rate limiter."""
    queue = RateLimitedEvaluationQueue(rate_limit_rpm=50)

    async def add(a: int, b: int) -> int:
        return a + b

    result = await queue.execute(add, 3, 7)
    assert result == 10
    assert queue.get_recent_dispatch_count() == 1
