"""Groq provider — fast hosted Llama / Mixtral inference."""
from __future__ import annotations

import os
from typing import Any

from ..base import BaseLLM
from .local_embedder import LocalEmbedder


class GroqLLM(BaseLLM):
    """LLM provider for Groq's hosted models."""

    name = "groq"

    def __init__(self) -> None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY is not set")
        from groq import Groq

        self._client = Groq(api_key=api_key)
        self._model = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
        self._embedder = LocalEmbedder()

    def generate(
        self,
        system: str,
        messages: list[dict[str, str]],
        **kwargs: Any,
    ) -> str:
        try:
            resp = self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": "system", "content": system}, *messages],
                temperature=kwargs.get("temperature", 0.2),
                max_tokens=kwargs.get("max_tokens", 2048),
            )
            return resp.choices[0].message.content or ""
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"Groq generation failed: {exc}") from exc

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self._embedder.embed(texts)
