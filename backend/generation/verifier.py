"""Grounding verifier — second LLM pass to fact-check each draft sentence.

The drafter is told to cite every factual claim with ``[SOURCE N]``. This
module takes the resulting draft, splits it into sentences, and asks the LLM
"is this sentence DIRECTLY supported by the sources it cites?" — sentence by
sentence. The result is exposed to the UI so reviewers can see exactly which
claims passed and which need a closer look.
"""
from __future__ import annotations

import json
import re
from typing import Iterable

from ..llm import get_llm


SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\[\"'])")
CITE_RE = re.compile(r"\[SOURCE\s+(\d+)\]", re.IGNORECASE)


def split_sentences(text: str) -> list[str]:
    """Light sentence splitter that preserves headings and short lines.

    We split on sentence-final punctuation followed by an uppercase letter, and
    keep markdown headings / list lines intact (they end without punctuation).
    """
    sentences: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        # Headings, list bullets, and short labels are kept whole — they are
        # unlikely to contain factual claims that need verification on their
        # own (the bullet's body, on the next chunk of text, will be checked).
        if (
            stripped.startswith(("#", "-", "*", ">", "|"))
            or stripped.endswith(":")
            or len(stripped) < 25
        ):
            sentences.append(stripped)
            continue
        parts = SENT_SPLIT_RE.split(stripped)
        for p in parts:
            p = p.strip()
            if p:
                sentences.append(p)
    return sentences


def parse_citations(sentence: str) -> list[int]:
    return sorted({int(m.group(1)) for m in CITE_RE.finditer(sentence)})


SYSTEM_PROMPT = (
    "You are an exacting legal fact-checker. For each draft sentence below "
    "and the SOURCES it cites, decide whether the sentence is DIRECTLY and "
    "SPECIFICALLY supported by those sources. A sentence that adds material "
    "not in the sources, or that paraphrases too loosely, is NOT supported. "
    "Be strict but fair: minor rewording is fine; new facts, dates, names, "
    "or numbers not present in the cited sources are not.\n\n"
    "Respond with STRICT JSON ONLY — an array of objects, one per input "
    'sentence, in order, of the form: '
    '[{"i": 0, "supported": true, "reason": "<=15 words"}]. No prose, no '
    "markdown fences."
)


def _build_user_msg(items: list[dict], sources: list[dict]) -> str:
    src_block = "\n\n".join(
        f"[SOURCE {s['index']}]\n{s['chunk'].strip()}" for s in sources
    )
    sent_block = "\n".join(
        f'{{"i": {it["i"]}, "sentence": {json.dumps(it["sentence"])}, '
        f'"cites": {it["citations"]}}}'
        for it in items
    )
    return (
        "SOURCES:\n\n"
        f"{src_block}\n\n"
        "SENTENCES TO VERIFY (each cites a subset of the sources by number):\n"
        f"{sent_block}\n\n"
        "Return the JSON array now."
    )


def _parse_json_array(text: str) -> list[dict]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
    try:
        data = json.loads(text)
    except Exception:
        start, end = text.find("["), text.rfind("]")
        if start == -1 or end <= start:
            return []
        try:
            data = json.loads(text[start : end + 1])
        except Exception:
            return []
    return data if isinstance(data, list) else []


def verify_grounding(
    draft: str,
    sources: list[dict],
) -> tuple[list[dict], float]:
    """Verify each sentence in ``draft`` against ``sources``.

    Returns ``(rows, score)`` where ``rows`` is one record per sentence
    ``{sentence, citations, status, reason}`` and ``score`` is the fraction
    of *cited* sentences that passed (or 1.0 if there are none to check).
    """
    sentences = split_sentences(draft)
    items: list[dict] = []
    for i, s in enumerate(sentences):
        cites = parse_citations(s)
        items.append({"i": i, "sentence": s, "citations": cites})

    to_verify = [it for it in items if it["citations"]]

    rows: list[dict] = []
    by_i: dict[int, dict] = {}
    if to_verify:
        try:
            llm = get_llm()
            raw = llm.generate(
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": _build_user_msg(to_verify, sources)}],
                temperature=0.0,
                max_tokens=1200,
            )
            for r in _parse_json_array(raw):
                if isinstance(r, dict) and "i" in r:
                    by_i[int(r["i"])] = r
        except Exception as exc:  # noqa: BLE001
            print(f"[verifier] LLM call failed: {exc}")

    passed = 0
    cited = 0
    for it in items:
        if not it["citations"]:
            rows.append(
                {
                    "sentence": it["sentence"],
                    "citations": [],
                    "status": "skipped",
                    "reason": "no citation — not treated as a factual claim",
                }
            )
            continue
        cited += 1
        r = by_i.get(it["i"])
        if r is None:
            rows.append(
                {
                    "sentence": it["sentence"],
                    "citations": it["citations"],
                    "status": "unknown",
                    "reason": "verifier returned no result",
                }
            )
            continue
        supported = bool(r.get("supported"))
        if supported:
            passed += 1
        rows.append(
            {
                "sentence": it["sentence"],
                "citations": it["citations"],
                "status": "supported" if supported else "unsupported",
                "reason": str(r.get("reason", ""))[:200],
            }
        )

    score = (passed / cited) if cited else 1.0
    return rows, score
