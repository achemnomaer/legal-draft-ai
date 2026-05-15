"""Character-window chunking with overlap.

Uses ~4 chars per token as a heuristic so we get ~512-token chunks with
~50-token overlap (2048 char chunks, 200 char overlap by default).
"""
from __future__ import annotations

from dataclasses import dataclass


CHUNK_CHARS = 2048
CHUNK_OVERLAP = 200


@dataclass
class Chunk:
    """A single retrievable chunk of text along with provenance metadata."""

    chunk_index: int
    text: str
    page_hint: int


def _page_hint(start: int, page_offsets: list[int]) -> int:
    """Return the 1-indexed page number containing the given char offset."""
    if not page_offsets:
        return 1
    page = 1
    for i, off in enumerate(page_offsets):
        if start >= off:
            page = i + 1
        else:
            break
    return page


def chunk_document(
    pages: list[str],
    chunk_chars: int = CHUNK_CHARS,
    overlap: int = CHUNK_OVERLAP,
) -> list[Chunk]:
    """Split ``pages`` into overlapping char windows.

    Args:
        pages: List of per-page text strings (page 1 at index 0).
        chunk_chars: Window size in characters.
        overlap: Overlap in characters between consecutive windows.

    Returns:
        A list of :class:`Chunk` objects.
    """
    page_offsets: list[int] = []
    pieces: list[str] = []
    cursor = 0
    sep = "\n\n"
    for p in pages:
        page_offsets.append(cursor)
        pieces.append(p)
        cursor += len(p) + len(sep)
    full = sep.join(pieces)

    if not full.strip():
        return []

    if overlap >= chunk_chars:
        overlap = chunk_chars // 4

    chunks: list[Chunk] = []
    start = 0
    idx = 0
    n = len(full)
    while start < n:
        end = min(start + chunk_chars, n)
        text = full[start:end].strip()
        if text:
            chunks.append(
                Chunk(
                    chunk_index=idx,
                    text=text,
                    page_hint=_page_hint(start, page_offsets),
                )
            )
            idx += 1
        if end >= n:
            break
        start = end - overlap
    return chunks
