"""Pydantic models for learned preferences."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class Preference(BaseModel):
    """A single learned operator preference rule."""

    id: int
    doc_id: Optional[str] = None
    draft_type: str
    preference_text: str
    created_at: str
    times_applied: int = 0
