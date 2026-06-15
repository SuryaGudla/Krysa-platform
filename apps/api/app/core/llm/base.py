from abc import ABC, abstractmethod
from typing import AsyncGenerator, List


class LLMProvider(ABC):
    """Base class for all LLM providers."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier."""
        ...

    @property
    @abstractmethod
    def default_model(self) -> str:
        """Default model for this provider."""
        ...

    @abstractmethod
    async def stream(
        self, messages: List[dict], model: str | None = None, **kwargs
    ) -> AsyncGenerator[str, None]:
        """
        Stream response as SSE events.
        Each yielded string should be in format: 'data: {"content": "..."}\n\n'
        Final yield should be: 'data: [DONE]\n\n'
        """
        ...
        yield ""  # type: ignore

    @abstractmethod
    def is_configured(self) -> bool:
        """Check if this provider has the required configuration."""
        ...
