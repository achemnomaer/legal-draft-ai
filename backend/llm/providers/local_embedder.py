"""Local embedding helper backed by sentence-transformers.

Used by Groq and Gemini so retrieval quality is identical regardless of the
generation provider.
"""
from __future__ import annotations

import os
import threading
from typing import Optional

_MODEL_LOCK = threading.Lock()
_MODEL = None  # type: ignore[var-annotated]


class LocalEmbedder:
    """Singleton wrapper around a sentence-transformers model."""

    def __init__(self, model_name: Optional[str] = None) -> None:
        self.model_name = model_name or os.getenv("EMBED_MODEL", "all-MiniLM-L6-v2")

    def _load(self):
        global _MODEL
        if _MODEL is None:
            with _MODEL_LOCK:
                if _MODEL is None:
                    from sentence_transformers import SentenceTransformer

                    _MODEL = SentenceTransformer(self.model_name)
        return _MODEL

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Encode ``texts`` into a list of float vectors."""
        if not texts:
            return []
        model = self._load()
        vectors = model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
        return [v.tolist() for v in vectors]
