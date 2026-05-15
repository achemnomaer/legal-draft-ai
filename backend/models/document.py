"""Pydantic models for document ingestion."""
from __future__ import annotations

from pydantic import BaseModel, Field


class StructuredFields(BaseModel):
    """LLM-extracted structured representation of a legal document."""

    doc_type: str = Field("", description="Best-guess document category, e.g. 'NDA'.")
    parties: list[str] = Field(default_factory=list)
    dates: list[str] = Field(default_factory=list)
    key_clauses: list[str] = Field(default_factory=list)
    summary: str = ""


class IngestionQuality(BaseModel):
    """OCR / extraction quality signals so reviewers can spot fuzzy inputs."""

    used_ocr: bool = False
    page_count: int = 0
    mean_ocr_confidence: float | None = Field(
        default=None,
        description="Mean per-word OCR confidence (0–100) across OCR'd pages.",
    )
    low_confidence_pages: list[int] = Field(
        default_factory=list,
        description="1-indexed pages whose OCR confidence fell below 70%.",
    )


class IngestResponse(BaseModel):
    """Response payload from ``POST /ingest``."""

    doc_id: str
    filename: str
    raw_text: str
    structured: StructuredFields
    quality: IngestionQuality = Field(default_factory=IngestionQuality)


class DocumentListItem(BaseModel):
    """Lightweight document descriptor for listing endpoints."""

    doc_id: str
    filename: str
    doc_type: str
    summary: str
    created_at: str


class DocumentDetail(BaseModel):
    """Full document record returned by ``GET /documents/{doc_id}``."""

    doc_id: str
    filename: str
    raw_text: str
    structured: StructuredFields
    created_at: str
    quality: IngestionQuality = Field(default_factory=IngestionQuality)
