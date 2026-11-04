import asyncio
import base64
import json
import logging
from typing import Any, Callable, Coroutine, Dict, List, Optional, Union
import litellm

from app.core.config import settings
from app.evaluation.provider import (
    AirGappedEgressError,
    InvalidPromptError,
    LLMProvider,
    LocalInferenceConnectionError,
    LocalInferenceProvider,
    MockLLMProvider,
    ModelGatewayError,
    RateLimitExceededError,
)

logger = logging.getLogger(__name__)


def enforce_zdr_configuration() -> None:
    """
    Enforces enterprise Zero-Data-Retention (ZDR) and privacy controls on LiteLLM.
    Disables telemetry, external logging, and ensures unknown parameters are dropped safely.
    """
    litellm.drop_params = True
    litellm.telemetry = False
    litellm.turn_off_message_logging = True
    # Clear any external telemetry or logging callbacks
    litellm.success_callback = []
    litellm.failure_callback = []
    litellm._async_success_callback = []
    litellm._async_failure_callback = []


class LiteLLMGateway(LLMProvider):
    """
    Production LLM gateway adapter powered by LiteLLM.
    Enforces Zero-Data-Retention (ZDR) and handles HTTP 429 rate limits
    via exponential backoff (2s, 4s, 8s, up to 4 retries).
    """

    def __init__(
        self,
        model: Optional[str] = None,
        initial_delay: Optional[float] = None,
        max_delay: Optional[float] = None,
        max_attempts: Optional[int] = None,
        sleep_fn: Optional[Callable[[float], Coroutine[Any, Any, None]]] = None,
    ):
        enforce_zdr_configuration()
        self.model = model or settings.MODEL_PROVIDER
        self.initial_delay = (
            initial_delay if initial_delay is not None else settings.LLM_RETRY_INITIAL_DELAY
        )
        self.max_delay = (
            max_delay if max_delay is not None else settings.LLM_RETRY_MAX_DELAY
        )
        self.max_attempts = (
            max_attempts if max_attempts is not None else settings.LLM_RETRY_MAX_ATTEMPTS
        )
        self._sleep_fn = sleep_fn or asyncio.sleep
        self.zdr_headers = {"X-Zero-Data-Retention": "true"}

    @property
    def provider_name(self) -> str:
        return f"litellm:{self.model}"

    def build_multimodal_messages(
        self,
        prompt: Union[str, Dict[str, Any]],
        image_crops: Optional[List[Union[str, bytes]]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Constructs standardized chat messages conforming to LiteLLM / OpenAI / Anthropic
        multimodal format, embedding image crops as URLs or base64 data URIs.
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
                    # Treat raw string as base64 or URL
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

    def _is_rate_limit_error(self, exc: Exception) -> bool:
        """Determines if the caught exception corresponds to an HTTP 429 / RateLimit."""
        if isinstance(exc, litellm.RateLimitError):
            return True
        status_code = getattr(exc, "status_code", None) or getattr(exc, "http_status", None)
        if status_code == 429:
            return True
        err_msg = str(exc).lower()
        if "rate limit" in err_msg or "429" in err_msg or "resource_exhausted" in err_msg:
            return True
        return False

    async def evaluate_question_chunk(
        self,
        prompt: Union[str, Dict[str, Any]],
        image_crops: Optional[List[Union[str, bytes]]] = None,
        **kwargs: Any,
    ) -> Any:
        """
        Submits prompt and image crops to upstream LLM via LiteLLM with exponential backoff on 429.
        """
        messages = self.build_multimodal_messages(prompt, image_crops)

        # Merge headers with ZDR enforcement
        extra_headers = dict(self.zdr_headers)
        if "extra_headers" in kwargs:
            extra_headers.update(kwargs.pop("extra_headers"))

        retries = 0
        last_error: Optional[Exception] = None

        while retries <= self.max_attempts:
            try:
                response = await litellm.acompletion(
                    model=self.model,
                    messages=messages,
                    extra_headers=extra_headers,
                    **kwargs,
                )

                # Extract and parse response
                content = response.choices[0].message.content
                if isinstance(content, str):
                    stripped = content.strip()
                    # Attempt parsing structured JSON if output resembles JSON
                    if (stripped.startswith("{") and stripped.endswith("}")) or (
                        stripped.startswith("[") and stripped.endswith("]")
                    ):
                        try:
                            return json.loads(stripped)
                        except json.JSONDecodeError:
                            pass
                return content

            except Exception as exc:
                if self._is_rate_limit_error(exc):
                    last_error = exc
                    retries += 1
                    if retries > self.max_attempts:
                        logger.error(
                            f"Model gateway rate limit exceeded after {self.max_attempts} retries: {exc}"
                        )
                        raise RateLimitExceededError(
                            message=f"Rate limit exceeded after {self.max_attempts} retries: {exc}",
                            attempts=self.max_attempts,
                        ) from exc

                    delay = min(self.initial_delay * (2 ** (retries - 1)), self.max_delay)
                    logger.warning(
                        f"HTTP 429 RateLimit encountered on {self.model}. "
                        f"Retry {retries}/{self.max_attempts} after backoff {delay:.2f}s."
                    )
                    await self._sleep_fn(delay)
                else:
                    logger.exception(f"LiteLLMGateway evaluation error: {exc}")
                    if isinstance(exc, ModelGatewayError):
                        raise
                    raise ModelGatewayError(f"LiteLLMGateway invocation failed: {exc}") from exc


def get_llm_provider(
    model: Optional[str] = None,
    **kwargs: Any,
) -> LLMProvider:
    """
    Pluggable factory returning an instance of LLMProvider.
    Reads settings.MODEL_PROVIDER by default, supporting dynamic switching
    (e.g., 'gemini/gemini-1.5-pro', 'gpt-4o', 'claude-3-5-sonnet', or 'mock').
    Dynamically routes to LocalInferenceProvider when LOCAL_INFERENCE_ENDPOINT
    is set or endpoint is provided, enforcing strict air-gapped zero-egress controls.
    """
    endpoint = kwargs.pop("endpoint", None) or settings.LOCAL_INFERENCE_ENDPOINT
    allow_fallback = kwargs.pop(
        "allow_fallback", settings.LOCAL_INFERENCE_ALLOW_FALLBACK
    )
    fallback_provider = kwargs.pop("fallback_provider", None)

    if endpoint:
        litellm_allowed_kwargs = {"initial_delay", "max_delay", "max_attempts", "sleep_fn"}
        litellm_kwargs = {k: v for k, v in kwargs.items() if k in litellm_allowed_kwargs}

        if allow_fallback and fallback_provider is None:
            fallback_provider = LiteLLMGateway(
                model=settings.MODEL_PROVIDER, **litellm_kwargs
            )

        # Check if caller explicitly requested an external cloud model
        if model is not None:
            if model == "mock" or model.startswith("mock"):
                return MockLLMProvider(provider_name=model, **kwargs)

            cloud_prefixes = ("gemini", "gpt", "claude", "anthropic", "azure")
            is_cloud = any(model.lower().startswith(p) for p in cloud_prefixes)
            if is_cloud:
                if not allow_fallback:
                    raise AirGappedEgressError(
                        f"External cloud model '{model}' is disallowed under air-gapped isolation "
                        f"(LOCAL_INFERENCE_ENDPOINT is configured and allow_fallback=False)"
                    )
                # Fallback allowed: use specified cloud model as fallback provider
                fallback_provider = LiteLLMGateway(model=model, **litellm_kwargs)
                return LocalInferenceProvider(
                    endpoint=endpoint,
                    model=settings.LOCAL_INFERENCE_MODEL,
                    allow_fallback=allow_fallback,
                    fallback_provider=fallback_provider,
                    **kwargs,
                )

            target_model = model
        else:
            target_model = settings.LOCAL_INFERENCE_MODEL

        return LocalInferenceProvider(
            endpoint=endpoint,
            model=target_model,
            allow_fallback=allow_fallback,
            fallback_provider=fallback_provider,
            **kwargs,
        )

    # Standard cloud or mock routing when no local inference endpoint configured
    target_model = model or settings.MODEL_PROVIDER

    if not target_model:
        raise ValueError("No model provider specified and settings.MODEL_PROVIDER is empty")

    if target_model == "mock" or target_model.startswith("mock"):
        return MockLLMProvider(provider_name=target_model, **kwargs)

    return LiteLLMGateway(model=target_model, **kwargs)
