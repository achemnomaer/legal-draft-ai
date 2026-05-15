"""Persist raw operator edit pairs to SQLite."""
from __future__ import annotations

import uuid

from ..db import EditRow, get_session


def store_edit(
    draft_id: str,
    doc_id: str,
    draft_type: str,
    original_draft: str,
    edited_draft: str,
) -> str:
    """Insert an edit row and return its generated ``edit_id``."""
    edit_id = str(uuid.uuid4())
    with get_session() as s:
        s.add(
            EditRow(
                edit_id=edit_id,
                draft_id=draft_id,
                doc_id=doc_id,
                draft_type=draft_type,
                original_draft=original_draft,
                edited_draft=edited_draft,
            )
        )
        s.commit()
    return edit_id
