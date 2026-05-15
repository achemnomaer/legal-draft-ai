"""Seed the preference store with realistic 'operator edit' patterns.

Why this exists:
- The edit-learning loop is the differentiating feature of this project.
- A reviewer who opens the app for the first time will see 0 learned
  preferences, which makes the loop look unused. This script primes the
  store with 2 plausible preferences per draft type, so the very first
  draft of any type already shows the loop in action and the A/B compare
  view has something interesting to render.

Two modes:

1.  HTTP mode (default): If the backend is running, post real edit pairs
    to ``POST /edits`` so the regular pipeline (LLM diff analysis →
    extracted preferences) is exercised end-to-end. Requires the backend
    to be reachable at ``API_BASE`` and a working ``LLM_PROVIDER``.

2.  Direct mode (``--direct``): Skip the LLM and call
    ``preference_store.add_preferences`` with a hand-written set of
    preferences. Useful for offline reviewers and CI.

Usage::

    python samples/seed_edits.py                  # HTTP mode against localhost:8000
    python samples/seed_edits.py --direct         # offline / no LLM needed
    python samples/seed_edits.py --base http://localhost:8000
"""
from __future__ import annotations

import argparse
import os
import sys
import time

# Make ``backend`` importable when running this script from project root
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)


# (draft_type, hand-written preference rules to inject in --direct mode)
DIRECT_PREFERENCES: dict[str, list[str]] = {
    "case_summary": [
        "Open every case summary with a one-line CASE CAPTION line in the form: PARTY A v. PARTY B (jurisdiction, year).",
        "Always include a 'Procedural Posture' section even if the answer is 'Not stated in the sources.' — never silently omit it.",
    ],
    "notice_summary": [
        "Lead the summary with the deadline date in bold, e.g. '**Deadline: September 15, 2024**', so the operator can see the urgency at a glance.",
        "End every notice summary with a 'Consequences of non-compliance' bullet list quoting the cited statute or clause verbatim.",
    ],
    "title_review": [
        "Group encumbrances by category (liens, easements, restrictions, leases) using H3 headings.",
        "Always finish with a 'Recommendation' line: PROCEED, PROCEED WITH CONDITIONS, or DO NOT PROCEED, plus one sentence of reasoning.",
    ],
    "internal_memo": [
        "Use the strict TO / FROM / DATE / RE header block — no preamble before it.",
        "Limit 'Brief Answer' to two sentences; deeper analysis belongs in 'Discussion'.",
    ],
    "document_checklist": [
        "Render the checklist as a Markdown table with columns: Item · Why needed · Status (provided / missing / unclear).",
        "Sort items so 'missing' rows appear first, then 'unclear', then 'provided'.",
    ],
}


# Edit pairs that, when fed to ``POST /edits``, should make the LLM extract
# preferences similar to the DIRECT_PREFERENCES above. Kept short and
# generic so they don't depend on any specific document being ingested.
HTTP_EDIT_PAIRS: dict[str, tuple[str, str]] = {
    "case_summary": (
        # original
        "## Case Summary\n\nThis matter involves a dispute between two parties [SOURCE 1].",
        # edited
        "**CASE CAPTION:** Aurora Robotics v. Helios Capital (Delaware, 2024)\n\n## Procedural Posture\nNot stated in the sources.\n\n## Case Summary\n\nThis matter involves a dispute between two parties [SOURCE 1].",
    ),
    "notice_summary": (
        "## Summary of Notice\nThe recipient must vacate by September 15, 2024 [SOURCE 1].",
        "**Deadline: September 15, 2024**\n\n## Summary of Notice\nThe recipient must vacate by the deadline [SOURCE 1].\n\n## Consequences of non-compliance\n- Failure to comply will result in legal proceedings [SOURCE 1].",
    ),
    "title_review": (
        "## Title Review\nThe property has several encumbrances [SOURCE 1].",
        "## Title Review\n\n### Liens\n- Mortgage lien held by First Bank [SOURCE 1].\n\n### Easements\nNot stated in the sources.\n\n## Recommendation\nPROCEED WITH CONDITIONS — clear the mortgage lien before closing.",
    ),
    "internal_memo": (
        "## Internal Memo\n\nThis memo addresses the question of whether the contract is enforceable [SOURCE 1].",
        "TO: Senior Partner\nFROM: Associate\nDATE: 2024-03-12\nRE: Enforceability of the NDA\n\n## Brief Answer\nLikely yes. The NDA satisfies the standard elements under Delaware law [SOURCE 1].\n\n## Discussion\n...",
    ),
    "document_checklist": (
        "## Document Checklist\n- Signed contract — provided [SOURCE 1]\n- Witness statement — missing\n- Insurance certificate — provided [SOURCE 2]",
        "## Document Checklist\n\n| Item | Why needed | Status |\n|---|---|---|\n| Witness statement | Required for evidentiary support | missing |\n| Signed contract | Establishes the agreement | provided |\n| Insurance certificate | Proves coverage | provided |",
    ),
}


def seed_direct() -> None:
    """Insert preferences directly into the SQLite preference store."""
    from backend.learning.preference_store import add_preferences

    total = 0
    for draft_type, prefs in DIRECT_PREFERENCES.items():
        rows = add_preferences(draft_type=draft_type, preference_texts=prefs)
        print(f"[seed:direct] {draft_type}: +{len(rows)} preference(s)")
        total += len(rows)
    print(f"[seed:direct] Done. Inserted {total} preferences across {len(DIRECT_PREFERENCES)} draft types.")


def seed_http(base: str) -> None:
    """Use the running backend to exercise the real LLM-based extractor."""
    import httpx

    # We need a real doc_id and draft_id pair to satisfy /edits. Pick the
    # first document the backend knows about; if there isn't one, instruct
    # the user to upload something first.
    try:
        docs = httpx.get(f"{base}/documents", timeout=10).json()
    except Exception as exc:
        print(f"[seed:http] Cannot reach backend at {base}: {exc}")
        sys.exit(1)
    if not docs:
        print(
            "[seed:http] No documents ingested yet. Upload at least one first "
            "(e.g. samples/nda.pdf), then re-run this script."
        )
        sys.exit(1)
    doc_id = docs[0]["doc_id"]
    print(f"[seed:http] Using doc_id={doc_id} ('{docs[0]['filename']}') as a stand-in.")

    total = 0
    for draft_type, (original, edited) in HTTP_EDIT_PAIRS.items():
        # Generate a draft of this type so we have a draft_id to attach the
        # edit to. We don't actually use the returned text — we replace it
        # with our hand-crafted (original, edited) pair below.
        try:
            draft = httpx.post(
                f"{base}/draft",
                json={
                    "doc_id": doc_id,
                    "draft_type": draft_type,
                    "verify_grounding": False,  # save tokens
                },
                timeout=120,
            ).json()
            draft_id = draft["draft_id"]
        except Exception as exc:
            print(f"[seed:http] generate {draft_type} failed: {exc}")
            continue

        try:
            resp = httpx.post(
                f"{base}/edits",
                json={
                    "draft_id": draft_id,
                    "doc_id": doc_id,
                    "draft_type": draft_type,
                    "original_draft": original,
                    "edited_draft": edited,
                },
                timeout=60,
            ).json()
            extracted = resp.get("extracted_preferences", [])
            print(
                f"[seed:http] {draft_type}: +{len(extracted)} preferences from edit "
                f"(eg. \"{(extracted or [''])[0][:80]}\")"
            )
            total += len(extracted)
        except Exception as exc:
            print(f"[seed:http] /edits {draft_type} failed: {exc}")
        time.sleep(0.5)

    print(f"[seed:http] Done. Extracted {total} preferences from edits via the real LLM pipeline.")


def main() -> None:
    p = argparse.ArgumentParser(description="Seed the LegalDraft AI preference store.")
    p.add_argument("--direct", action="store_true", help="Skip HTTP/LLM and write preferences straight to SQLite.")
    p.add_argument("--base", default=os.environ.get("API_BASE", "http://localhost:8000"))
    args = p.parse_args()

    if args.direct:
        seed_direct()
    else:
        seed_http(args.base.rstrip("/"))


if __name__ == "__main__":
    main()
