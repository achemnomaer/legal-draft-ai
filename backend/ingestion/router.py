"""Ingestion router: POST /ingest, GET /documents, GET /documents/{doc_id}."""
from __future__ import annotations

import json
import os
import uuid

from fastapi import APIRouter, File, HTTPException, UploadFile
from sqlmodel import select

from ..db import DocumentRow, get_session
from ..models.document import (
    DocumentDetail,
    DocumentListItem,
    IngestResponse,
    IngestionQuality,
    StructuredFields,
)
from ..rag import store as rag_store
from ..rag.chunker import chunk_document
from .extractor import extract_any
from .structured import extract_structured


router = APIRouter(tags=["ingestion"])


ALLOWED_EXT = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}


@router.post("/ingest", response_model=IngestResponse)
async def ingest(file: UploadFile = File(...)) -> IngestResponse:
    """Accept a file upload, extract text (PDF/OCR), index chunks, and
    return structured fields."""
    filename = file.filename or "upload.bin"
    ext = os.path.splitext(filename)[1].lower()
    if ext and ext not in ALLOWED_EXT:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {sorted(ALLOWED_EXT)}",
        )

    try:
        data = await file.read()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Could not read upload: {exc}")

    if not data:
        raise HTTPException(status_code=400, detail="Empty upload")

    # Optionally persist the original file to disk for traceability
    upload_dir = os.getenv("UPLOAD_DIR", "./.data/uploads")
    os.makedirs(upload_dir, exist_ok=True)

    try:
        extraction = extract_any(filename, data)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Extraction failed: {exc}")

    if not extraction.full_text.strip():
        raise HTTPException(
            status_code=422,
            detail="No text could be extracted from the document.",
        )

    doc_id = str(uuid.uuid4())
    # Save raw file
    try:
        with open(os.path.join(upload_dir, f"{doc_id}_{filename}"), "wb") as fh:
            fh.write(data)
    except Exception as exc:  # noqa: BLE001
        print(f"[ingestion] failed to persist upload: {exc}")

    # Structured field extraction
    structured = extract_structured(extraction.full_text)

    # Chunk + index for RAG
    page_texts = [p.text for p in extraction.pages]
    chunks = chunk_document(page_texts)
    try:
        rag_store.upsert_chunks(doc_id, chunks)
    except Exception as exc:  # noqa: BLE001
        # Don't lose the document if RAG indexing fails — surface a warning
        print(f"[ingestion] chunk indexing failed: {exc}")

    quality = IngestionQuality(
        used_ocr=extraction.used_ocr,
        page_count=len(extraction.pages),
        mean_ocr_confidence=(
            round(extraction.mean_ocr_confidence, 1)
            if extraction.mean_ocr_confidence is not None
            else None
        ),
        low_confidence_pages=list(extraction.low_confidence_pages),
    )

    # Persist
    try:
        with get_session() as s:
            s.add(
                DocumentRow(
                    doc_id=doc_id,
                    filename=filename,
                    raw_text=extraction.full_text,
                    structured_json=structured.model_dump_json(),
                    quality_json=quality.model_dump_json(),
                )
            )
            s.commit()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"DB persist failed: {exc}")

    return IngestResponse(
        doc_id=doc_id,
        filename=filename,
        raw_text=extraction.full_text,
        structured=structured,
        quality=quality,
    )


@router.get("/documents", response_model=list[DocumentListItem])
def list_documents() -> list[DocumentListItem]:
    """List all ingested documents, newest first."""
    with get_session() as s:
        rows = s.exec(select(DocumentRow).order_by(DocumentRow.created_at.desc())).all()
    out: list[DocumentListItem] = []
    for row in rows:
        try:
            sf = StructuredFields(**json.loads(row.structured_json))
        except Exception:
            sf = StructuredFields()
        out.append(
            DocumentListItem(
                doc_id=row.doc_id,
                filename=row.filename,
                doc_type=sf.doc_type,
                summary=sf.summary,
                created_at=row.created_at.isoformat(),
            )
        )
    return out


@router.get("/documents/{doc_id}", response_model=DocumentDetail)
def get_document(doc_id: str) -> DocumentDetail:
    """Return a single document's stored detail."""
    with get_session() as s:
        row = s.get(DocumentRow, doc_id)
    if row is None:
        raise HTTPException(status_code=404, detail="document not found")
    try:
        sf = StructuredFields(**json.loads(row.structured_json))
    except Exception:
        sf = StructuredFields()
    quality = IngestionQuality()
    if row.quality_json:
        try:
            quality = IngestionQuality(**json.loads(row.quality_json))
        except Exception:
            quality = IngestionQuality()
    return DocumentDetail(
        doc_id=row.doc_id,
        filename=row.filename,
        raw_text=row.raw_text,
        structured=sf,
        created_at=row.created_at.isoformat(),
        quality=quality,
    )
