"""Google Gemini provider via the official Gemini REST API.

Using REST keeps the dependency surface small: no extra Google SDK package is
required, and Docker builds only need the already-installed ``httpx`` package.
"""
from __future__ import annotations

import os
from typing import Any

import httpx

from ..base import BaseLLM
from .local_embedder import LocalEmbedder


class GeminiLLM(BaseLLM):
    """LLM provider for Google Gemini models."""

    name = "gemini"

    def __init__(self) -> None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set")
        self._api_key = api_key
        self._model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        self._embedder = LocalEmbedder()

    def generate(
        self,
        system: str,
        messages: list[dict[str, str]],
        **kwargs: Any,
    ) -> str:
        try:
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"{self._model_name}:generateContent"
            )
            contents = [
                {
                    "role": "user" if m["role"] == "user" else "model",
                    "parts": [{"text": m["content"]}],
                }
                for m in messages
            ]
            payload = {
                "system_instruction": {"parts": [{"text": system}]},
                "contents": contents,
                "generationConfig": {
                    "temperature": kwargs.get("temperature", 0.2),
                    "maxOutputTokens": kwargs.get("max_tokens", 2048),
                },
            }
            headers = {
                "x-goog-api-key": self._api_key,
                "Content-Type": "application/json",
            }
            with httpx.Client(timeout=120.0) as client:
                response = client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
            parts = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [])
            )
            return "".join(str(p.get("text", "")) for p in parts).strip()
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"Gemini generation failed: {exc}") from exc

    def embed(self, texts: list[str]) -> list[list[float]]:
        # Use local embedder for consistency across providers.
        return self._embedder.embed(texts)
