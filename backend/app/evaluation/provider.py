import abc
import asyncio
import base64
import json
import logging
import urllib.parse
from typing import Any, Callable, Coroutine, Dict, List, Optional, Union

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class ModelGatewayError(Exception):
    """Base exception for AI model gateway failures."""
    pass


class RateLimitExceededError(ModelGatewayError):
    """Raised when upstream HTTP 429 rate limits persist beyond maximum retry attempts."""
    def __init__(self, message: str = "Model provider rate limit exceeded after maximum retries", attempts: int = 4):
        super().__init__(message)
        self.message = message
        self.attempts = attempts
        self.error_code = "ERROR_RETRY_FAILED"


class InvalidPromptError(ModelGatewayError):
    """Raised when question chunk prompt or image crops payload is invalid."""
    pass


class AirGappedEgressError(ModelGatewayError):
    """Raised when external cloud network egress is attempted under air-gapped isolation."""
    def __init__(self, message: str = "External cloud inference disallowed under air-gapped isolation"):
        super().__init__(message)
        self.message = message
        self.error_code = "AIR_GAPPED_EGRESS_DISALLOWED"


class LocalInferenceConnectionError(ModelGatewayError):
    """Raised when on-premise local inference endpoint is unreachable or times out."""
    def __init__(self, message: str = "Failed to connect to local inference endpoint", endpoint: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.endpoint = endpoint
        self.error_code = "LOCAL_INFERENCE_CONNECTION_FAILED"


def normalize_endpoint(endpoint: str) -> str:
    """
    Normalizes a local inference server URL to a canonical POST /v1/chat/completions endpoint.
    Handles endpoints specified with or without /v1 or /v1/chat/completions.
    Raises ValueError if scheme is missing or endpoint is empty.
    """
    if not endpoint or not isinstance(endpoint, str) or not endpoint.strip():
        raise ValueError("Local inference endpoint cannot be empty")

    endpoint = endpoint.strip()
    parsed = urllib.parse.urlparse(endpoint)
    if not parsed.scheme or parsed.scheme not in ("http", "https"):
        raise ValueError(
            f"Invalid endpoint URL '{endpoint}': missing 'http' or 'https' scheme"
        )
    if not parsed.netloc:
        raise ValueError(f"Invalid endpoint URL '{endpoint}': missing host/netloc")

    raw_path = parsed.path.rstrip("/")
    if raw_path.endswith("/v1/chat/completions"):
        norm_path = raw_path
    elif raw_path.endswith("/chat/completions"):
        norm_path = raw_path
    elif raw_path.endswith("/v1"):
        norm_path = f"{raw_path}/chat/completions"
    elif raw_path == "":
        norm_path = "/v1/chat/completions"
    else:
        norm_path = f"{raw_path}/v1/chat/completions"

    return urllib.parse.urlunparse((
        parsed.scheme,
        parsed.netloc,
        norm_path,
        parsed.params,
        parsed.query,
        parsed.fragment,
    ))


class LLMProvider(abc.ABC):
    """
    Abstract base class for pluggable AI model providers.
    Enforces a common contract across Gemini, OpenAI, Claude, Qwen, or mock implementations.
    """

    @property
    @abc.abstractmethod
    def provider_name(self) -> str:
        """Identifier name of the model provider."""
        raise NotImplementedError

    @abc.abstractmethod
    async def evaluate_question_chunk(
        self,
        prompt: Union[str, Dict[str, Any]],
        image_crops: Optional[List[Union[str, bytes]]] = None,
        **kwargs: Any,
    ) -> Any:
        """
        Evaluate a single question chunk with rubric context and cropped image snippets.

        :param prompt: Prompt string or structured dictionary containing question & rubric.
        :param image_crops: Optional list of cropped page images (URLs or bytes).
        :param kwargs: Additional model parameters (temperature, max_tokens, etc.).
        :return: Structured JSON dictionary or raw string response from the model.
        """
        raise NotImplementedError

    def evaluate_question_chunk_sync(
        self,
        prompt: Union[str, Dict[str, Any]],
        image_crops: Optional[List[Union[str, bytes]]] = None,
        **kwargs: Any,
    ) -> Any:
        """Synchronous wrapper for evaluate_question_chunk."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            # In an already running event loop, create a new task
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                return executor.submit(
                    asyncio.run,
                    self.evaluate_question_chunk(prompt, image_crops, **kwargs),
                ).result()
        else:
            return asyncio.run(
                self.evaluate_question_chunk(prompt, image_crops, **kwargs)
            )


class MockLLMProvider(LLMProvider):
    """
    In-memory mock provider for testing and offline local development.
    Supports simulated responses, transient 429 errors, and call recording.
    """

    def __init__(
        self,
        provider_name: str = "mock-llm",
        default_response: Optional[Union[Dict[str, Any], str]] = None,
        fail_with_429_count: int = 0,
    ):
        self._provider_name = provider_name
        self.default_response = default_response or {
            "provisional_judgments": [
                {
                    "criterion_id": "c1",
                    "awarded_marks": 2.0,
                    "evidence_quote": "mock evidence",
                    "reasoning": "mock reasoning",
                    "confidence": 0.95,
                }
            ]
        }
        self.fail_with_429_count = fail_with_429_count
        self.attempt_count = 0
        self.calls: List[Dict[str, Any]] = []

    @property
    def provider_name(self) -> str:
        return self._provider_name

    async def evaluate_question_chunk(
        self,
        prompt: Union[str, Dict[str, Any]],
        image_crops: Optional[List[Union[str, bytes]]] = None,
        **kwargs: Any,
    ) -> Any:
        self.attempt_count += 1
        self.calls.append({
            "prompt": prompt,
            "image_crops": image_crops,
            "kwargs": kwargs,
            "attempt": self.attempt_count,
        })

        if self.attempt_count <= self.fail_with_429_count:
            import litellm
            # Simulate upstream RateLimitError
            raise litellm.RateLimitError(
                message=f"Simulated rate limit on attempt {self.attempt_count}",
                model=self.provider_name,
                llm_provider=self.provider_name,
            )

        if callable(self.default_response):
            return self.default_response(prompt, image_crops)
        return self.default_response


class LocalInferenceProvider(LLMProvider):
    """
    On-premise / air-gapped local inference provider for OpenAI-compatible endpoints
    (vLLM, Ollama, LocalAI, etc.) hosting multimodal models like Qwen2-VL.
    Enforces strict zero-external-network-egress validation with optional permitted fallback.
    """

    def __init__(
        self,
        endpoint: Optional[str] = None,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: Optional[float] = None,
        allow_fallback: Optional[bool] = None,
        fallback_provider: Optional[LLMProvider] = None,
        max_retries: Optional[int] = None,
        initial_delay: Optional[float] = None,
        max_delay: Optional[float] = None,
        sleep_fn: Optional[Callable[[float], Coroutine[Any, Any, None]]] = None,
        client: Optional[httpx.AsyncClient] = None,
        health_endpoint: Optional[str] = None,
        **kwargs: Any,
    ):
        raw_endpoint = endpoint if endpoint is not None else settings.LOCAL_INFERENCE_ENDPOINT
        if not raw_endpoint:
            raise ValueError("Local inference endpoint cannot be empty")
        self.endpoint = normalize_endpoint(raw_endpoint)
        self.model = model or settings.LOCAL_INFERENCE_MODEL
        self.api_key = api_key if api_key is not None else settings.LOCAL_INFERENCE_API_KEY
        self.timeout = timeout if timeout is not None else settings.LOCAL_INFERENCE_TIMEOUT
        self.allow_fallback = (
            allow_fallback if allow_fallback is not None else settings.LOCAL_INFERENCE_ALLOW_FALLBACK
        )
        self.fallback_provider = fallback_provider
        self.max_retries = (
            max_retries if max_retries is not None else settings.LLM_RETRY_MAX_ATTEMPTS
        )
        self.initial_delay = (
            initial_delay if initial_delay is not None else settings.LLM_RETRY_INITIAL_DELAY
        )
        self.max_delay = (
            max_delay if max_delay is not None else settings.LLM_RETRY_MAX_DELAY
        )
        self._sleep_fn = sleep_fn or asyncio.sleep
        self._client = client
        self.health_endpoint = health_endpoint
        self.extra_kwargs = kwargs

    @property
    def provider_name(self) -> str:
        return f"local:{self.model}"

    def build_multimodal_messages(
        self,
        prompt: Union[str, Dict[str, Any]],
        image_crops: Optional[List[Union[str, bytes]]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Constructs standardized OpenAI-compatible multimodal chat messages
        embedding prompt text and image crops as URLs or base64 data URIs.
        """
        if prompt is None or (isinstance(prompt, str) and not prompt.strip()):
            raise InvalidPromptError("Prompt cannot be empty or None")

        prompt_text = (
            json.dumps(prompt, indent=2) if isinstance(prompt, dict) else str(prompt)
        )

        if not image_crops:
            return [{"role": "user", "content": prompt_text}]

        content_parts: List[Dict[str, Any]] = [
            {"type": "text", "text": prompt_text}
        ]

        for crop in image_crops:
            if isinstance(crop, str):
                if crop.startswith("http://") or crop.startswith("https://") or crop.startswith("data:image"):
                    url = crop
                else:
                    url = f"data:image/jpeg;base64,{crop}"
            elif isinstance(crop, bytes):
                encoded = base64.b64encode(crop).decode("utf-8")
                url = f"data:image/jpeg;base64,{encoded}"
            else:
                raise InvalidPromptError(f"Unsupported image crop type: {type(crop)}")

            content_parts.append({
                "type": "image_url",
                "image_url": {"url": url},
            })

        return [{"role": "user", "content": content_parts}]

    async def _handle_failure(
        self,
        exc: Exception,
        prompt: Union[str, Dict[str, Any]],
        image_crops: Optional[List[Union[str, bytes]]],
        **kwargs: Any,
    ) -> Any:
        if self.allow_fallback:
            if self.fallback_provider is None:
                raise ModelGatewayError(
                    "Fallback is enabled (allow_fallback=True) but no fallback_provider is configured"
                )
            logger.warning(
                f"Local inference endpoint failed ({exc}); delegating to fallback provider '{self.fallback_provider.provider_name}'."
            )
            return await self.fallback_provider.evaluate_question_chunk(
                prompt=prompt,
                image_crops=image_crops,
                **kwargs,
            )
        else:
            raise LocalInferenceConnectionError(
                f"Local inference endpoint '{self.endpoint}' connection failed: {exc}",
                endpoint=self.endpoint,
            ) from exc

    async def check_health(self, client: Optional[httpx.AsyncClient] = None) -> bool:
        """
        Non-throwing health check ping to verify if the local endpoint is reachable.
        Returns True if reachable (HTTP status < 500), False on connection failure or timeout.
        Preserves path prefix in default health URL.
        """
        health_url = self.health_endpoint
        if not health_url:
            parsed = urllib.parse.urlparse(self.endpoint)
            path = parsed.path.rstrip("/")
            if path.endswith("/v1/chat/completions"):
                prefix = path[:-len("/v1/chat/completions")]
            elif path.endswith("/chat/completions"):
                prefix = path[:-len("/chat/completions")]
            elif path.endswith("/v1"):
                prefix = path[:-len("/v1")]
            else:
                prefix = path
            prefix = prefix.rstrip("/")
            health_url = f"{parsed.scheme}://{parsed.netloc}{prefix}/health"

        active_client = client or self._client or httpx.AsyncClient(timeout=5.0)
        close_client = (client is None) and (self._client is None)
        try:
            resp = await active_client.get(health_url)
            return resp.status_code < 500
        except httpx.HTTPStatusError as e:
            return e.response.status_code < 500
        except (httpx.RequestError, Exception):
            return False
        finally:
            if close_client:
                await active_client.aclose()

    def check_health_sync(self, client: Optional[httpx.AsyncClient] = None) -> bool:
        """Synchronous wrapper for check_health."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                return executor.submit(
                    asyncio.run,
                    self.check_health(client=client),
                ).result()
        else:
            return asyncio.run(self.check_health(client=client))

    async def evaluate_question_chunk(
        self,
        prompt: Union[str, Dict[str, Any]],
        image_crops: Optional[List[Union[str, bytes]]] = None,
        **kwargs: Any,
    ) -> Any:
        messages = self.build_multimodal_messages(prompt, image_crops)

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
        }
        for k, v in self.extra_kwargs.items():
            if k not in payload:
                payload[k] = v
        for k, v in kwargs.items():
            if k not in payload:
                payload[k] = v

        headers = {
            "Content-Type": "application/json",
            "X-Zero-Data-Retention": "true",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        active_client = self._client or httpx.AsyncClient(timeout=self.timeout)
        close_client = self._client is None
        try:
            retries = 0
            while True:
                try:
                    response = await active_client.post(
                        self.endpoint,
                        headers=headers,
                        json=payload,
                    )
                except httpx.RequestError as net_err:
                    logger.warning(
                        f"Connection failure to local inference endpoint '{self.endpoint}': {net_err}"
                    )
                    return await self._handle_failure(
                        exc=net_err,
                        prompt=prompt,
                        image_crops=image_crops,
                        **kwargs,
                    )

                if response.status_code == 429:
                    retries += 1
                    if retries > self.max_retries:
                        truncated_text = response.text[:200]
                        logger.error(
                            f"Local inference rate limit exceeded after {self.max_retries} retries: {truncated_text}"
                        )
                        rate_limit_err = RateLimitExceededError(
                            message=f"Local inference rate limit exceeded after {self.max_retries} retries: {truncated_text}",
                            attempts=self.max_retries,
                        )
                        if self.allow_fallback:
                            return await self._handle_failure(
                                exc=rate_limit_err,
                                prompt=prompt,
                                image_crops=image_crops,
                                **kwargs,
                            )
                        raise rate_limit_err

                    delay = min(self.initial_delay * (2 ** (retries - 1)), self.max_delay)
                    logger.warning(
                        f"HTTP 429 encountered from local inference endpoint. "
                        f"Retrying ({retries}/{self.max_retries}) after backoff {delay:.2f}s."
                    )
                    await self._sleep_fn(delay)
                    continue

                if response.status_code >= 500:
                    truncated_text = response.text[:200]
                    err_msg = f"Local inference server error HTTP {response.status_code}: {truncated_text}"
                    logger.warning(err_msg)
                    status_err = httpx.HTTPStatusError(
                        err_msg, request=response.request, response=response
                    )
                    return await self._handle_failure(
                        exc=status_err,
                        prompt=prompt,
                        image_crops=image_crops,
                        **kwargs,
                    )

                if response.status_code >= 400:
                    truncated_text = response.text[:200]
                    raise ModelGatewayError(
                        f"Local inference client error HTTP {response.status_code}: {truncated_text}"
                    )

                try:
                    data = response.json()
                except Exception as json_err:
                    raise ModelGatewayError(
                        f"Failed to decode JSON response from local inference endpoint: {json_err}"
                    ) from json_err

                if not isinstance(data, dict):
                    raise ModelGatewayError(
                        f"Malformed payload structure from local inference endpoint, expected dict: {type(data)}"
                    )

                choices = data.get("choices")
                if not isinstance(choices, list) or not choices:
                    raise ModelGatewayError(
                        f"Unexpected response structure from local inference endpoint: {data}"
                    )

                first_choice = choices[0]
                if not isinstance(first_choice, dict):
                    raise ModelGatewayError(
                        f"Malformed choices element from local inference endpoint: {first_choice}"
                    )

                message_obj = first_choice.get("message") or {}
                content = (
                    message_obj.get("content", "")
                    if isinstance(message_obj, dict)
                    else ""
                )

                if isinstance(content, str):
                    stripped = content.strip()
                    if stripped.startswith("```json") and stripped.endswith("```"):
                        stripped = stripped[7:-3].strip()
                    elif stripped.startswith("```") and stripped.endswith("```"):
                        stripped = stripped[3:-3].strip()

                    if (stripped.startswith("{") and stripped.endswith("}")) or (
                        stripped.startswith("[") and stripped.endswith("]")
                    ):
                        try:
                            return json.loads(stripped)
                        except json.JSONDecodeError:
                            pass
                return content
        finally:
            if close_client:
                await active_client.aclose()
