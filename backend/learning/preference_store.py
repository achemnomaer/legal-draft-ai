"""CRUD for learned preference rules in SQLite."""
from __future__ import annotations

from typing import Optional

from sqlmodel import select

from ..db import PreferenceRow, get_session
from ..models.preference import Preference


def add_preferences(
    draft_type: str,
    preference_texts: list[str],
    doc_id: Optional[str] = None,
) -> list[PreferenceRow]:
    """Insert each non-empty preference text. Returns the inserted rows."""
    rows: list[PreferenceRow] = []
    cleaned = [p.strip() for p in preference_texts if p and p.strip()]
    if not cleaned:
        return rows
    with get_session() as s:
        for txt in cleaned:
            row = PreferenceRow(
                draft_type=draft_type,
                doc_id=doc_id,
                preference_text=txt,
            )
            s.add(row)
            rows.append(row)
        s.commit()
        for r in rows:
            s.refresh(r)
    return rows


def list_preferences(
    draft_type: str,
    doc_id: Optional[str] = None,
    limit: int = 12,
) -> list[Preference]:
    """List learned preferences for a given ``draft_type``.

    Doc-specific preferences (matching ``doc_id``) are included along with
    global preferences (``doc_id is None``).
    """
    with get_session() as s:
        stmt = select(PreferenceRow).where(PreferenceRow.draft_type == draft_type)
        rows = s.exec(stmt).all()
    # All preferences for this draft_type apply by default; doc-specific ones
    # ranked first when a doc_id is supplied. (Preferences generalize across
    # documents of the same draft_type — that is the point of the loop.)
    def _rank(r: PreferenceRow) -> tuple[int, str]:
        is_doc_match = 0 if (doc_id is not None and r.doc_id == doc_id) else 1
        return (is_doc_match, r.created_at.isoformat())

    filtered = sorted(rows, key=_rank)
    # Newest within the same rank bucket
    filtered = sorted(
        filtered, key=lambda r: (_rank(r)[0], -r.created_at.timestamp())
    )
    filtered = filtered[:limit]
    return [
        Preference(
            id=r.id or 0,
            doc_id=r.doc_id,
            draft_type=r.draft_type,
            preference_text=r.preference_text,
            created_at=r.created_at.isoformat(),
            times_applied=r.times_applied,
        )
        for r in filtered
    ]


def increment_applied(ids: list[int]) -> None:
    """Increment ``times_applied`` for the supplied preference ids."""
    if not ids:
        return
    with get_session() as s:
        for pid in ids:
            row = s.get(PreferenceRow, pid)
            if row is not None:
                row.times_applied += 1
                s.add(row)
        s.commit()
