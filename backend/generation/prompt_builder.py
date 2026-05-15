"""Prompt assembly for grounded draft generation."""
from __future__ import annotations

from typing import Iterable


DRAFT_TASK_INSTRUCTIONS: dict[str, str] = {
    "case_summary": (
        "Write a CASE SUMMARY suitable for a partner's review. Include: case "
        "caption / parties, key facts, procedural posture if visible, claims / "
        "causes of action, relief sought, and a short analysis section. Use "
        "clear section headings."
    ),
    "notice_summary": (
        "Write a SUMMARY OF NOTICE. Include: who issued it, who it was issued "
        "to, the legal basis cited, demands/actions required of the recipient, "
        "deadlines, and consequences of non-compliance. Use short headings."
    ),
    "title_review": (
        "Write a TITLE REVIEW NOTE. Include: property description, chain of "
        "title summary (if visible), parties of interest, encumbrances / "
        "liens / restrictions, any red flags, and a recommendation."
    ),
    "internal_memo": (
        "Write an INTERNAL MEMO to the file. Use the format: TO, FROM, DATE, "
        "RE, then sections: Question Presented, Brief Answer, Facts, "
        "Discussion, Conclusion."
    ),
    "document_checklist": (
        "Produce a DOCUMENT CHECKLIST as a numbered list. Each item: the "
        "document or piece of information needed, why it is needed, and a "
        "status hint if visible (provided / missing / unclear)."
    ),
}


SYSTEM_PROMPT_BASE = """You are LegalDraft AI, a careful assistant for legal practitioners.

GROUNDING RULES (ABSOLUTE):
- You may only state facts that are supported by the provided SOURCES.
- Every factual claim MUST end with one or more inline citations like [SOURCE 2].
- If the sources do not support a claim, omit it. Do not speculate.
- If information is missing, explicitly say so (e.g. "Not stated in the sources.").
- Do NOT invent names, dates, dollar amounts, or clause text.

STYLE:
- Professional, neutral, plain English.
- Use short section headings where appropriate.
- Keep the draft self-contained — a reader should not need to open the source document.
"""


def _format_sources(chunks: Iterable[dict]) -> str:
    """Render retrieved chunks as ``[SOURCE N]`` blocks."""
    lines: list[str] = []
    for i, c in enumerate(chunks, start=1):
        page = c.get("page_hint")
        header = f"[SOURCE {i}]"
        if page:
            header += f" (page ~{page})"
        lines.append(f"{header}\n{c.get('text', '').strip()}")
    return "\n\n".join(lines)


def build_prompt(
    draft_type: str,
    sources: list[dict],
    structured_summary: str = "",
    preferences: list[str] | None = None,
    user_query: str | None = None,
) -> tuple[str, list[dict]]:
    """Build (system_prompt, messages) for the LLM call.

    Returns the system prompt and a single-user-message list embedding the
    sources, task instructions, and any learned operator preferences.
    """
    preferences = preferences or []
    task = DRAFT_TASK_INSTRUCTIONS.get(
        draft_type,
        "Write a clear, structured legal draft appropriate for the document.",
    )

    pref_block = ""
    if preferences:
        bullet = "\n".join(f"- {p}" for p in preferences)
        pref_block = (
            "\n\nLEARNED OPERATOR PREFERENCES (apply these unless they conflict "
            "with the grounding rules):\n" + bullet
        )

    system = SYSTEM_PROMPT_BASE + pref_block

    summary_block = ""
    if structured_summary:
        summary_block = f"\n\nDOCUMENT SUMMARY (for orientation only, do not cite):\n{structured_summary}"

    query_block = ""
    if user_query:
        query_block = f"\n\nUSER FOCUS:\n{user_query.strip()}"

    sources_block = _format_sources(sources)

    user_msg = (
        f"TASK:\n{task}\n\n"
        f"SOURCES (use these and ONLY these for factual claims):\n\n"
        f"{sources_block}"
        f"{summary_block}"
        f"{query_block}\n\n"
        "Now write the draft. Remember to include [SOURCE N] citations after every "
        "factual claim. If a section cannot be supported, write \"Not stated in the sources.\""
    )

    return system, [{"role": "user", "content": user_msg}]
