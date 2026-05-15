"""Draft generation router."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..models.draft import DraftRequest, DraftResponse
from .drafter import generate_draft


router = APIRouter(tags=["generation"])


@router.post("/draft", response_model=DraftResponse)
def draft_endpoint(req: DraftRequest) -> DraftResponse:
    """Generate a grounded draft for the requested document + draft type."""
    try:
        return generate_draft(
            doc_id=req.doc_id,
            draft_type=req.draft_type,
            query=req.query,
            use_preferences=req.use_preferences,
            run_verifier=req.verify_grounding,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc))
