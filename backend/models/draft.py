"""Pydantic models for draft generation."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

DraftType = Literal[
    "case_summary",
    "notice_summary",
    "title_review",
    "internal_memo",
    "document_checklist",
]


class DraftRequest(BaseModel):
    """Request body for ``POST /draft``."""

    doc_id: str
    draft_type: DraftType
    query: Optional[str] = Field(
        default=None,
        description="Optional focusing question used to bias retrieval.",
    )
    use_preferences: bool = Field(
        default=True,
        description=(
            "If false, learned operator preferences are NOT injected into the "
            "prompt. Used by the UI's A/B compare view to demonstrate the "
            "effect of the edit-learning loop."
        ),
    )
    verify_grounding: bool = Field(
        default=True,
        description=(
            "If true, run a second LLM pass that fact-checks each draft "
            "sentence against its cited sources."
        ),
    )


class SourceChunk(BaseModel):
    """A retrieved source chunk referenced by ``[SOURCE N]``."""

    index: int
    chunk: str
    chunk_index: int
    doc_id: str
    page_hint: Optional[int] = None
    score: Optional[float] = None
    retrieval_sources: list[str] = Field(
        default_factory=list,
        description="Which retrievers surfaced this chunk: 'dense', 'bm25', or both.",
    )


VerificationStatus = Literal["supported", "unsupported", "unknown", "skipped"]


class VerifiedSentence(BaseModel):
    """One row of the per-sentence grounding verification result."""

    sentence: str
    citations: list[int] = Field(default_factory=list)
    status: VerificationStatus
    reason: str = ""


class DraftResponse(BaseModel):
    """Response payload from ``POST /draft``."""

    draft_id: str
    doc_id: str
    draft_type: DraftType
    draft: str
    sources: list[SourceChunk]
    applied_preferences: list[str] = Field(default_factory=list)
    verification: list[VerifiedSentence] = Field(default_factory=list)
    grounding_score: Optional[float] = Field(
        default=None,
        description="Fraction of cited sentences whose grounding the verifier confirmed (0.0–1.0).",
    )
