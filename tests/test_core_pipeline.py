from __future__ import annotations

import shutil
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.generation.prompt_builder import build_prompt
from backend.generation.verifier import parse_citations, split_sentences
from backend.ingestion.extractor import extract_any
from backend.llm.factory import get_llm
from backend.rag.chunker import chunk_document


ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"


class IngestionSmokeTests(unittest.TestCase):
    def test_text_pdf_extraction_returns_usable_text(self) -> None:
        path = SAMPLES / "nda.pdf"
        result = extract_any(path.name, path.read_bytes())

        self.assertFalse(result.used_ocr)
        self.assertGreater(len(result.full_text), 1000)
        self.assertIn("MUTUAL NON-DISCLOSURE AGREEMENT", result.full_text)
        self.assertIn("Aurora Robotics", result.full_text)
        self.assertEqual(result.low_confidence_pages, [])

    @unittest.skipUnless(shutil.which("tesseract"), "Tesseract OCR binary not installed")
    def test_image_ocr_extracts_notice_text_and_quality(self) -> None:
        path = SAMPLES / "eviction_notice.png"
        result = extract_any(path.name, path.read_bytes())

        self.assertTrue(result.used_ocr)
        self.assertIn("NOTICE TO PAY RENT OR QUIT", result.full_text)
        self.assertIsNotNone(result.mean_ocr_confidence)
        self.assertGreater(result.mean_ocr_confidence or 0, 70)


class RetrievalAndPromptTests(unittest.TestCase):
    def test_chunker_preserves_page_hints_and_overlap(self) -> None:
        page1 = "A" * 120
        page2 = "B" * 120
        chunks = chunk_document([page1, page2], chunk_chars=80, overlap=20)

        self.assertGreaterEqual(len(chunks), 3)
        self.assertEqual(chunks[0].page_hint, 1)
        self.assertTrue(any(c.page_hint == 2 for c in chunks))
        self.assertTrue(all(c.text for c in chunks))

    def test_grounded_prompt_numbers_sources_and_preferences(self) -> None:
        system, messages = build_prompt(
            draft_type="notice_summary",
            sources=[
                {
                    "text": "Date Issued: September 8, 2024. Rent owed: $1,850.",
                    "page_hint": 1,
                }
            ],
            structured_summary="Notice to pay rent or quit.",
            preferences=["Lead with the deadline."],
            user_query="focus on deadlines",
        )

        self.assertIn("LEARNED OPERATOR PREFERENCES", system)
        self.assertIn("Lead with the deadline.", system)
        self.assertIn("[SOURCE 1]", messages[0]["content"])
        self.assertIn("focus on deadlines", messages[0]["content"])
        self.assertIn("use these and ONLY these", messages[0]["content"])


class GroundingHelpersTests(unittest.TestCase):
    def test_citation_parser_deduplicates_and_sorts(self) -> None:
        cites = parse_citations("Facts [SOURCE 3] and [source 1] and again [SOURCE 3].")

        self.assertEqual(cites, [1, 3])

    def test_sentence_splitter_keeps_headings_and_sentences(self) -> None:
        rows = split_sentences("## Facts\nAurora signed the NDA [SOURCE 1]. Helios signed it too [SOURCE 1].")

        self.assertIn("## Facts", rows)
        self.assertIn("Aurora signed the NDA [SOURCE 1].", rows)
        self.assertIn("Helios signed it too [SOURCE 1].", rows)


class ProviderConfigTests(unittest.TestCase):
    def test_factory_rejects_unsupported_providers(self) -> None:
        get_llm.cache_clear()
        with patch.dict("os.environ", {"LLM_PROVIDER": "unsupported"}, clear=False):
            with self.assertRaisesRegex(RuntimeError, "groq, gemini"):
                get_llm()
        get_llm.cache_clear()


if __name__ == "__main__":
    unittest.main()
