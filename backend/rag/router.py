"""Internal RAG query endpoint (also useful for debugging / UI source preview)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import store


router = APIRouter(tags=["rag"])


class QueryRequest(BaseModel):
    """Request body for ``POST /query``."""

    query: str
    doc_id: Optional[str] = None
    top_k: int = 5


class QueryHit(BaseModel):
    """A single retrieved chunk."""

    text: str
    chunk_index: int
    doc_id: str
    page_hint: int
    score: Optional[float] = None


class QueryResponse(BaseModel):
    """Response payload for ``POST /query``."""

    hits: list[QueryHit]


@router.post("/query", response_model=QueryResponse)
def query_endpoint(req: QueryRequest) -> QueryResponse:
    """Embed ``req.query`` and return the top-k matching chunks."""
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="query must not be empty")
    try:
        hits = store.query(req.query, doc_id=req.doc_id, top_k=req.top_k)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return QueryResponse(hits=[QueryHit(**h) for h in hits])
