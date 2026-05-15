"""LLM-driven extraction of reusable operator preferences from an edit diff."""
from __future__ import annotations

import difflib
import json
import re

from ..llm import get_llm


SYSTEM_PROMPT = (
    "You analyze pairs of legal drafts: the original AI-generated draft and the "
    "operator-corrected final version. Your job is to identify 2-4 CONCRETE, "
    "REUSABLE preferences the operator demonstrated. Good preferences describe "
    "tone, structure, what to include/exclude, terminology, citation style, "
    "or formatting — things that should generalize to future drafts of the "
    "same type. Avoid one-off content changes (specific names, dates, dollar "
    "amounts). Each preference must be a single short imperative sentence "
    "(<=140 chars).\n\n"
    "Return STRICT JSON: an array of strings, no prose, no markdown fences."
)


def _diff(original: str, edited: str) -> str:
    """Return a unified diff between original and edited drafts."""
    lines = list(
        difflib.unified_diff(
            original.splitlines(),
            edited.splitlines(),
            lineterm="",
            fromfile="original",
            tofile="edited",
            n=3,
        )
    )
    return "\n".join(lines)


def _parse_json_array(text: str) -> list[str]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
    # Try direct parse
    try:
        data = json.loads(text)
    except Exception:
        start = text.find("[")
        end = text.rfind("]")
        if start == -1 or end == -1 or end <= start:
            return []
        try:
            data = json.loads(text[start : end + 1])
        except Exception:
            return []
    if not isinstance(data, list):
        return []
    out: list[str] = []
    for item in data:
        if isinstance(item, str):
            s = item.strip().strip("-• ").strip()
            if s:
                out.append(s[:200])
    # Deduplicate while preserving order
    seen = set()
    unique = []
    for p in out:
        key = p.lower()
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique[:6]


def extract_preferences(
    draft_type: str,
    original: str,
    edited: str,
) -> list[str]:
    """Run the LLM to extract reusable preferences from an edit pair."""
    if original.strip() == edited.strip():
        return []
    diff = _diff(original, edited)
    # Cap input size for small context windows
    original_snip = original[:4000]
    edited_snip = edited[:4000]
    diff_snip = diff[:4000]

    user_msg = (
        f"DRAFT TYPE: {draft_type}\n\n"
        f"ORIGINAL DRAFT:\n{original_snip}\n\n"
        f"OPERATOR-CORRECTED DRAFT:\n{edited_snip}\n\n"
        f"UNIFIED DIFF:\n{diff_snip}\n\n"
        "Return a JSON array of 2-4 reusable preference strings."
    )

    llm = get_llm()
    try:
        raw = llm.generate(
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_msg}],
            temperature=0.1,
            max_tokens=500,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[learning] pattern extraction LLM call failed: {exc}")
        return []

    return _parse_json_array(raw)
