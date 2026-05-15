"""LLM-driven structured field extraction from raw document text."""
from __future__ import annotations

import json
import re

from ..llm import get_llm
from ..models.document import StructuredFields


SYSTEM_PROMPT = (
    "You are a meticulous legal analyst. Read the document text and return a "
    "STRICT JSON object (no prose, no markdown fences) describing it with these "
    "fields:\n"
    '  - "doc_type": short string, e.g. "NDA", "Lease Agreement", "Eviction Notice".\n'
    '  - "parties": array of party names appearing in the document.\n'
    '  - "dates": array of important date strings exactly as they appear.\n'
    '  - "key_clauses": 3-7 short strings naming the major clauses or obligations.\n'
    '  - "summary": 2-3 sentence neutral summary.\n'
    "Only output valid JSON."
)


def _extract_json_block(text: str) -> str:
    """Best-effort: return the first {...} object substring from ``text``."""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    # Find outermost JSON object
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


def extract_structured(raw_text: str) -> StructuredFields:
    """Use the configured LLM to extract structured fields from raw text."""
    llm = get_llm()
    # Truncate input to a safe size for small context windows
    snippet = raw_text[:12000]
    user_msg = (
        "DOCUMENT TEXT:\n\n" + snippet + "\n\nReturn ONLY the JSON object."
    )
    try:
        raw = llm.generate(
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_msg}],
            temperature=0.0,
            max_tokens=900,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[ingestion] structured extraction LLM call failed: {exc}")
        return StructuredFields(summary=raw_text[:300])

    payload = _extract_json_block(raw)
    try:
        data = json.loads(payload)
    except Exception:
        print("[ingestion] structured extraction returned non-JSON; falling back")
        return StructuredFields(summary=raw_text[:300])

    def _as_list(v) -> list[str]:
        if isinstance(v, list):
            return [str(x).strip() for x in v if str(x).strip()]
        if isinstance(v, str) and v.strip():
            return [v.strip()]
        return []

    return StructuredFields(
        doc_type=str(data.get("doc_type", "") or "").strip(),
        parties=_as_list(data.get("parties")),
        dates=_as_list(data.get("dates")),
        key_clauses=_as_list(data.get("key_clauses")),
        summary=str(data.get("summary", "") or "").strip(),
    )
