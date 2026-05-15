"""Thin wrapper around the LLM provider's ``embed`` method."""
from __future__ import annotations

from ..llm import get_llm


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a list of texts using the configured provider."""
    llm = get_llm()
    return llm.embed(texts)
