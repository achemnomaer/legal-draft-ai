"""Pydantic models for edit capture / learning loop."""
from __future__ import annotations

from pydantic import BaseModel

from .draft import DraftType


class EditRequest(BaseModel):
    """Request body for ``POST /edits``."""

    draft_id: str
    doc_id: str
    draft_type: DraftType
    original_draft: str
    edited_draft: str


class EditResponse(BaseModel):
    """Response payload from ``POST /edits``."""

    edit_id: str
    extracted_preferences: list[str]
    message: str
