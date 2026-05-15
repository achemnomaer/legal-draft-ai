"""ChromaDB-backed vector store (persisted to disk).

Embeddings are pre-computed via the LLM factory's local embedder, so retrieval
quality is identical across LLM providers.
"""
from __future__ import annotations

import os
import threading
from typing import Any, Optional

from .chunker import Chunk
from .embedder import embed_texts


_CLIENT_LOCK = threading.Lock()
_CLIENT = None
_COLLECTION = None
COLLECTION_NAME = "legaldraft_chunks"


def _get_collection():
    """Return a cached Chroma collection persisted at ``CHROMA_PATH``."""
    global _CLIENT, _COLLECTION
    if _COLLECTION is not None:
        return _COLLECTION
    with _CLIENT_LOCK:
        if _COLLECTION is not None:
            return _COLLECTION
        import chromadb
        from chromadb.config import Settings

        path = os.getenv("CHROMA_PATH", "./.data/chroma")
        os.makedirs(path, exist_ok=True)
        _CLIENT = chromadb.PersistentClient(
            path=path,
            settings=Settings(anonymized_telemetry=False, allow_reset=True),
        )
        # ChromaDB 1.x: HNSW config moved from `metadata={"hnsw:space": ...}`
        # (legacy) to a dedicated `configuration={"hnsw": {...}}` dict.
        # We also pass `embedding_function=None` because we always supply
        # pre-computed embeddings — this prevents Chroma 1.x from trying to
        # load its default ONNX model on first use.
        _COLLECTION = _CLIENT.get_or_create_collection(
            name=COLLECTION_NAME,
            configuration={"hnsw": {"space": "cosine"}},
            embedding_function=None,
        )
        return _COLLECTION


def upsert_chunks(doc_id: str, chunks: list[Chunk]) -> int:
    """Embed and upsert chunks for ``doc_id``. Returns the number stored."""
    if not chunks:
        return 0
    col = _get_collection()
    texts = [c.text for c in chunks]
    try:
        vectors = embed_texts(texts)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Embedding failed during upsert: {exc}") from exc

    ids = [f"{doc_id}:{c.chunk_index}" for c in chunks]
    metadatas = [
        {
            "doc_id": doc_id,
            "chunk_index": c.chunk_index,
            "page_hint": c.page_hint,
        }
        for c in chunks
    ]
    try:
        col.upsert(ids=ids, embeddings=vectors, documents=texts, metadatas=metadatas)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Chroma upsert failed: {exc}") from exc
    return len(chunks)


def query(
    query_text: str,
    doc_id: Optional[str] = None,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Embed ``query_text`` and retrieve the top-k chunks.

    If ``doc_id`` is given, retrieval is filtered to that document.
    Returns a list of ``{"text", "chunk_index", "doc_id", "page_hint", "score"}``.
    """
    col = _get_collection()
    try:
        vec = embed_texts([query_text])
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Embedding failed during query: {exc}") from exc

    where = {"doc_id": doc_id} if doc_id else None
    try:
        res = col.query(
            query_embeddings=vec,
            n_results=top_k,
            where=where,
        )
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Chroma query failed: {exc}") from exc

    docs = (res.get("documents") or [[]])[0]
    metas = (res.get("metadatas") or [[]])[0]
    dists = (res.get("distances") or [[]])[0]

    out: list[dict[str, Any]] = []
    for text, meta, dist in zip(docs, metas, dists):
        out.append(
            {
                "text": text,
                "chunk_index": int(meta.get("chunk_index", 0)),
                "doc_id": str(meta.get("doc_id", "")),
                "page_hint": int(meta.get("page_hint", 1)),
                # cosine distance -> similarity
                "score": 1.0 - float(dist) if dist is not None else None,
            }
        )
    return out


def delete_doc(doc_id: str) -> None:
    """Remove all chunks for ``doc_id``."""
    col = _get_collection()
    try:
        col.delete(where={"doc_id": doc_id})
    except Exception as exc:  # noqa: BLE001
        print(f"[rag] delete_doc({doc_id}) failed: {exc}")
