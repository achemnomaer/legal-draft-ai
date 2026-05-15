"""LLM factory — returns a provider instance based on env config.

Only Groq and Gemini are intentionally supported for this assessment. Keeping
the provider surface small makes the project easier to test and explain.
"""
from __future__ import annotations

import os
from functools import lru_cache

from .base import BaseLLM


@lru_cache(maxsize=1)
def get_llm() -> BaseLLM:
    """Return the configured :class:`BaseLLM` provider singleton."""
    provider = (os.getenv("LLM_PROVIDER") or "groq").strip().lower()

    if provider == "groq":
        from .providers.groq_llm import GroqLLM

        return GroqLLM()
    if provider == "gemini":
        from .providers.gemini_llm import GeminiLLM

        return GeminiLLM()

    raise RuntimeError(
        f"Unknown LLM_PROVIDER='{provider}'. "
        "Expected one of: groq, gemini."
    )
