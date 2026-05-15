"""SQLite (SQLModel) database setup shared across modules."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel, Session, create_engine


def _utcnow() -> datetime:
    """Timezone-aware UTC now. ``datetime.utcnow()`` is deprecated in 3.12+."""
    return datetime.now(timezone.utc)


# ---------- Tables ----------


class DocumentRow(SQLModel, table=True):
    """Persisted ingested document record."""

    __tablename__ = "documents"

    doc_id: str = Field(primary_key=True)
    filename: str
    raw_text: str
    structured_json: str  # JSON-serialized StructuredFields
    quality_json: Optional[str] = None  # JSON-serialized IngestionQuality
    created_at: datetime = Field(default_factory=_utcnow)


class DraftRow(SQLModel, table=True):
    """Persisted draft generation record (so /edits can resolve draft_id)."""

    __tablename__ = "drafts"

    draft_id: str = Field(primary_key=True)
    doc_id: str = Field(index=True)
    draft_type: str = Field(index=True)
    draft_text: str
    sources_json: str
    created_at: datetime = Field(default_factory=_utcnow)


class EditRow(SQLModel, table=True):
    """Persisted operator edit pair."""

    __tablename__ = "edits"

    id: Optional[int] = Field(default=None, primary_key=True)
    edit_id: str = Field(index=True)
    draft_id: str = Field(index=True)
    doc_id: str = Field(index=True)
    draft_type: str = Field(index=True)
    original_draft: str
    edited_draft: str
    created_at: datetime = Field(default_factory=_utcnow)


class PreferenceRow(SQLModel, table=True):
    """Learned preference rule injected into future drafts."""

    __tablename__ = "preferences"

    id: Optional[int] = Field(default=None, primary_key=True)
    doc_id: Optional[str] = Field(default=None, index=True)
    draft_type: str = Field(index=True)
    preference_text: str
    created_at: datetime = Field(default_factory=_utcnow)
    times_applied: int = 0


# ---------- Engine ----------

_engine = None


def _db_path() -> str:
    raw = os.getenv("SQLITE_PATH", "./.data/legaldraft.db")
    os.makedirs(os.path.dirname(raw), exist_ok=True)
    return raw


def get_engine():
    """Return a cached SQLModel engine, creating tables on first use."""
    global _engine
    if _engine is None:
        path = _db_path()
        _engine = create_engine(
            f"sqlite:///{path}",
            connect_args={"check_same_thread": False},
        )
        SQLModel.metadata.create_all(_engine)
        _run_lightweight_migrations(_engine)
    return _engine


def _run_lightweight_migrations(engine) -> None:
    """Idempotent ALTER TABLE migrations for SQLite.

    SQLModel's ``create_all`` only creates missing *tables*, not missing
    *columns*. We add columns introduced after the initial release here so
    existing databases keep working without a manual reset.
    """
    from sqlalchemy import text

    migrations = [
        # Added with the OCR-quality feature.
        "ALTER TABLE documents ADD COLUMN quality_json TEXT",
    ]
    with engine.begin() as conn:
        for stmt in migrations:
            try:
                conn.execute(text(stmt))
            except Exception:
                # Column already exists — SQLite raises OperationalError; we
                # swallow it because this path is the steady state.
                pass


def get_session() -> Session:
    """Open a new SQLModel session (caller is responsible for closing)."""
    return Session(get_engine())
