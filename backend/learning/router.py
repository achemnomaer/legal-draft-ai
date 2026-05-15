"""Edit learning loop router: POST /edits, GET /preferences/{draft_type}."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..models.edit import EditRequest, EditResponse
from ..models.preference import Preference
from .capture import store_edit
from .pattern_extractor import extract_preferences
from .preference_store import add_preferences, list_preferences


router = APIRouter(tags=["learning"])


@router.post("/edits", response_model=EditResponse)
def submit_edit(req: EditRequest) -> EditResponse:
    """Capture an operator edit, extract reusable preferences via the LLM,
    and persist them for future drafts of the same ``draft_type``."""
    if not req.original_draft.strip() or not req.edited_draft.strip():
        raise HTTPException(status_code=400, detail="drafts must be non-empty")

    try:
        edit_id = store_edit(
            draft_id=req.draft_id,
            doc_id=req.doc_id,
            draft_type=req.draft_type,
            original_draft=req.original_draft,
            edited_draft=req.edited_draft,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Could not store edit: {exc}")

    prefs = extract_preferences(
        draft_type=req.draft_type,
        original=req.original_draft,
        edited=req.edited_draft,
    )
    try:
        add_preferences(
            draft_type=req.draft_type, preference_texts=prefs, doc_id=req.doc_id
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[learning] failed to persist preferences: {exc}")

    msg = (
        f"{len(prefs)} preference{'s' if len(prefs) != 1 else ''} learned "
        f"from your edits."
        if prefs
        else "Edit stored; no reusable preferences detected."
    )
    return EditResponse(edit_id=edit_id, extracted_preferences=prefs, message=msg)


@router.get("/preferences/{draft_type}", response_model=list[Preference])
def get_preferences(draft_type: str) -> list[Preference]:
    """List learned preferences for the given ``draft_type``."""
    try:
        return list_preferences(draft_type=draft_type)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc))
