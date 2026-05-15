"""Abstract base class for all LLM providers."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseLLM(ABC):
    """Provider-agnostic LLM interface.

    Every concrete provider must implement both ``generate`` (chat completion)
    and ``embed`` (text -> dense vector). Groq and Gemini both delegate
    embeddings to :class:`LocalEmbedder`.
    """

    name: str = "base"

    @abstractmethod
    def generate(
        self,
        system: str,
        messages: list[dict[str, str]],
        **kwargs: Any,
    ) -> str:
        """Generate a chat completion.

        Args:
            system: System prompt.
            messages: List of ``{"role": "user"|"assistant", "content": str}``.
            **kwargs: Provider-specific overrides (temperature, max_tokens, ...).

        Returns:
            The assistant's text response.
        """

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of strings into dense vectors."""
