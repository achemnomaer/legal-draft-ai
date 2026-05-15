"""Hybrid retrieval: dense (Chroma) + BM25 keyword, fused via Reciprocal
Rank Fusion (RRF).

Why both?
- Dense embeddings catch paraphrases and semantic similarity.
- BM25 catches rare proper nouns, numbers, and exact phrasing the embedder
  may smooth over (e.g. "ORS 90.394", "$1,850", "Apartment 4C").

For a single-document query (the common case), BM25 over that document's
chunks is cheap and adds meaningful recall.
"""
from __future__ import annotations

import re
from typing import Any, Optional

from . import store as rag_store


_TOK_RE = re.compile(r"[A-Za-z0-9$%./]+")


def _tokenize(text: str) -> list[str]:
    """Lowercase tokenizer that keeps numbers, currency, and punctuation
    glyphs that matter in legal text (e.g. ``ors 90.394``, ``$1,850``)."""
    return [t.lower() for t in _TOK_RE.findall(text or "")]


def _fetch_doc_chunks(doc_id: str) -> list[dict[str, Any]]:
    """Fetch every chunk previously upserted for ``doc_id`` from Chroma."""
    col = rag_store._get_collection()
    try:
        res = col.get(where={"doc_id": doc_id})
    except Exception as exc:  # noqa: BLE001
        print(f"[hybrid] chroma get() failed for {doc_id}: {exc}")
        return []
    docs = res.get("documents") or []
    metas = res.get("metadatas") or []
    out: list[dict[str, Any]] = []
    for text, meta in zip(docs, metas):
        out.append(
            {
                "text": text,
                "chunk_index": int((meta or {}).get("chunk_index", 0)),
                "doc_id": str((meta or {}).get("doc_id", doc_id)),
                "page_hint": int((meta or {}).get("page_hint", 1)),
            }
        )
    return out


def _bm25_rank(query: str, chunks: list[dict[str, Any]], top_n: int) -> list[tuple[int, float]]:
    """BM25 ranking using ``rank_bm25``. Falls back to TF-overlap if the
    package is unavailable (the system is still functional)."""
    if not chunks:
        return []
    tokenized = [_tokenize(c["text"]) for c in chunks]
    q_toks = _tokenize(query)
    if not q_toks:
        return []
    try:
        from rank_bm25 import BM25Okapi  # type: ignore

        bm25 = BM25Okapi(tokenized)
        scores = bm25.get_scores(q_toks)
    except Exception:  # pragma: no cover — fallback only
        # Naive token-overlap fallback so retrieval still works
        scores = []
        q_set = set(q_toks)
        for toks in tokenized:
            scores.append(sum(1 for t in toks if t in q_set) / max(len(toks), 1))
    ranked = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)
    return ranked[:top_n]


def hybrid_query(
    query_text: str,
    doc_id: Optional[str] = None,
    top_k: int = 5,
    pool_size: int = 20,
    rrf_k: int = 60,
) -> list[dict[str, Any]]:
    """Run dense + BM25 retrieval and fuse with RRF.

    RRF score per document is ``sum(1 / (rrf_k + rank_in_each_list))`` over
    every list it appears in. ``rrf_k=60`` is the canonical default and damps
    the influence of any single list's tail.
    """
    # 1) Dense
    try:
        dense_hits = rag_store.query(query_text, doc_id=doc_id, top_k=pool_size)
    except Exception as exc:  # noqa: BLE001
        print(f"[hybrid] dense retrieval failed, BM25-only: {exc}")
        dense_hits = []

    # 2) BM25 over this doc's chunks (cheap; fetched from Chroma)
    bm25_hits: list[dict[str, Any]] = []
    if doc_id:
        chunks = _fetch_doc_chunks(doc_id)
        for idx, _score in _bm25_rank(query_text, chunks, top_n=pool_size):
            bm25_hits.append(chunks[idx])

    if not dense_hits and not bm25_hits:
        return []

    # 3) RRF fuse
    def _key(h: dict[str, Any]) -> tuple[str, int]:
        return (h["doc_id"], h["chunk_index"])

    scores: dict[tuple[str, int], float] = {}
    payloads: dict[tuple[str, int], dict[str, Any]] = {}
    sources_present: dict[tuple[str, int], set[str]] = {}

    for rank, h in enumerate(dense_hits):
        k = _key(h)
        scores[k] = scores.get(k, 0.0) + 1.0 / (rrf_k + rank + 1)
        payloads.setdefault(k, h)
        sources_present.setdefault(k, set()).add("dense")
    for rank, h in enumerate(bm25_hits):
        k = _key(h)
        scores[k] = scores.get(k, 0.0) + 1.0 / (rrf_k + rank + 1)
        # BM25 payloads don't carry a dense similarity score; only fill in
        # missing fields, don't clobber dense's "score".
        if k not in payloads:
            payloads[k] = h
        sources_present.setdefault(k, set()).add("bm25")

    fused = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
    out: list[dict[str, Any]] = []
    for k, fused_score in fused:
        item = dict(payloads[k])
        item["score"] = round(float(fused_score), 4)
        item["retrieval_sources"] = sorted(sources_present.get(k, set()))
        out.append(item)
    return out
