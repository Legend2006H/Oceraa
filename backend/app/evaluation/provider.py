import abc
import asyncio
from typing import Any, Dict, List, Optional, Union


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
