"""High-level draft generation orchestrator."""
from __future__ import annotations

import json
import uuid

from ..db import DocumentRow, DraftRow, get_session
from ..learning.preference_store import list_preferences, increment_applied
from ..llm import get_llm
from ..models.document import StructuredFields
from ..models.draft import DraftResponse, SourceChunk, VerifiedSentence
from ..rag.hybrid import hybrid_query
from .prompt_builder import build_prompt
from .verifier import verify_grounding


def _load_doc(doc_id: str) -> tuple[str, StructuredFields]:
    """Load raw text + structured fields for ``doc_id`` from SQLite."""
    with get_session() as s:
        row = s.get(DocumentRow, doc_id)
    if row is None:
        raise ValueError(f"Unknown doc_id: {doc_id}")
    try:
        sf = StructuredFields(**json.loads(row.structured_json))
    except Exception:
        sf = StructuredFields()
    return row.raw_text, sf


def generate_draft(
    doc_id: str,
    draft_type: str,
    query: str | None = None,
    top_k: int = 5,
    use_preferences: bool = True,
    run_verifier: bool = True,
) -> DraftResponse:
    """Retrieve top-k chunks (hybrid), build a grounded prompt, call the LLM,
    persist, then optionally run a grounding-verification pass."""
    raw_text, structured = _load_doc(doc_id)

    # Retrieval: bias query toward draft_type if no user query
    retrieval_query = (
        query
        or f"{draft_type.replace('_', ' ')} for {structured.doc_type or 'this document'}: "
        f"{structured.summary}"
    )
    hits = hybrid_query(retrieval_query, doc_id=doc_id, top_k=top_k)
    if not hits:
        # Fall back to a generic retrieval — shouldn't normally happen
        hits = hybrid_query(
            structured.summary or raw_text[:500], doc_id=doc_id, top_k=top_k
        )

    if use_preferences:
        preferences = list_preferences(draft_type=draft_type)
        pref_texts = [p.preference_text for p in preferences]
    else:
        preferences = []
        pref_texts = []

    system, messages = build_prompt(
        draft_type=draft_type,
        sources=hits,
        structured_summary=structured.summary,
        preferences=pref_texts,
        user_query=query,
    )

    llm = get_llm()
    try:
        draft_text = llm.generate(
            system=system, messages=messages, temperature=0.2, max_tokens=1800
        )
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Draft generation failed: {exc}") from exc

    sources = [
        SourceChunk(
            index=i + 1,
            chunk=h["text"],
            chunk_index=h["chunk_index"],
            doc_id=h["doc_id"],
            page_hint=h.get("page_hint"),
            score=h.get("score"),
            retrieval_sources=h.get("retrieval_sources", []),
        )
        for i, h in enumerate(hits)
    ]

    # Grounding verification (second pass)
    verification: list[VerifiedSentence] = []
    grounding_score: float | None = None
    if run_verifier:
        try:
            rows, score = verify_grounding(
                draft=draft_text,
                sources=[sc.model_dump() for sc in sources],
            )
            verification = [VerifiedSentence(**r) for r in rows]
            grounding_score = round(score, 3)
        except Exception as exc:  # noqa: BLE001
            print(f"[generation] verifier pass failed (non-fatal): {exc}")

    draft_id = str(uuid.uuid4())

    # Persist the draft so /edits can reference it
    try:
        with get_session() as s:
            s.add(
                DraftRow(
                    draft_id=draft_id,
                    doc_id=doc_id,
                    draft_type=draft_type,
                    draft_text=draft_text,
                    sources_json=json.dumps([sc.model_dump() for sc in sources]),
                )
            )
            s.commit()
    except Exception as exc:  # noqa: BLE001
        print(f"[generation] failed to persist draft: {exc}")

    # Mark applied preferences
    if preferences:
        try:
            increment_applied([p.id for p in preferences])
        except Exception as exc:  # noqa: BLE001
            print(f"[generation] could not increment preference counters: {exc}")

    return DraftResponse(
        draft_id=draft_id,
        doc_id=doc_id,
        draft_type=draft_type,  # type: ignore[arg-type]
        draft=draft_text,
        sources=sources,
        applied_preferences=pref_texts,
        verification=verification,
        grounding_score=grounding_score,
    )
