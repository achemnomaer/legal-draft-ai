"""Document text extraction: PyMuPDF with pytesseract fallback for scanned pages."""
from __future__ import annotations

import io
from dataclasses import dataclass, field

from .ocr import ocr_image_bytes, ocr_pil_image, ocr_with_confidence


# A page is treated as "scanned" if PyMuPDF returns fewer than this many chars.
SCAN_TEXT_THRESHOLD = 50


@dataclass
class ExtractedPage:
    """Text extracted from a single page along with provenance.

    ``ocr_confidence`` is the mean per-word OCR confidence (0..100) for pages
    that went through OCR. ``None`` for pages with embedded text.
    """

    page_number: int
    text: str
    used_ocr: bool = False
    ocr_confidence: float | None = None


@dataclass
class ExtractionResult:
    """Aggregate document extraction result."""

    pages: list[ExtractedPage] = field(default_factory=list)
    full_text: str = ""
    used_ocr: bool = False
    mean_ocr_confidence: float | None = None
    low_confidence_pages: list[int] = field(default_factory=list)


def _is_pdf(filename: str, data: bytes) -> bool:
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        return True
    # PDF magic bytes
    return data[:4] == b"%PDF"


def _is_image(filename: str) -> bool:
    name = (filename or "").lower()
    return name.endswith((".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif", ".webp"))


def extract_pdf(data: bytes) -> ExtractionResult:
    """Extract text from a PDF using PyMuPDF, falling back to OCR per page."""
    import fitz  # PyMuPDF

    pages: list[ExtractedPage] = []
    used_ocr_any = False

    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Failed to open PDF: {exc}") from exc

    try:
        for i, page in enumerate(doc):
            text = ""
            try:
                text = page.get_text("text") or ""
            except Exception:  # noqa: BLE001
                text = ""

            if len(text.strip()) < SCAN_TEXT_THRESHOLD:
                # Scanned / image page: rasterize and OCR
                ocr_text = ""
                conf: float | None = None
                try:
                    pix = page.get_pixmap(dpi=220)
                    img_bytes = pix.tobytes("png")
                    ocr_text, conf = ocr_with_confidence(img_bytes)
                except Exception as exc:  # noqa: BLE001
                    # Don't fail the whole document on a single OCR failure
                    print(f"[ingestion] OCR failed on page {i + 1}: {exc}")
                pages.append(
                    ExtractedPage(
                        page_number=i + 1,
                        text=ocr_text,
                        used_ocr=True,
                        ocr_confidence=conf,
                    )
                )
                used_ocr_any = used_ocr_any or bool(ocr_text)
            else:
                pages.append(ExtractedPage(page_number=i + 1, text=text))
    finally:
        doc.close()

    full = "\n\n".join(p.text.strip() for p in pages if p.text.strip())
    confs = [p.ocr_confidence for p in pages if p.ocr_confidence is not None]
    mean_conf = (sum(confs) / len(confs)) if confs else None
    low_pages = [p.page_number for p in pages if p.ocr_confidence is not None and p.ocr_confidence < 70]
    return ExtractionResult(
        pages=pages,
        full_text=full,
        used_ocr=used_ocr_any,
        mean_ocr_confidence=mean_conf,
        low_confidence_pages=low_pages,
    )


def extract_image(data: bytes) -> ExtractionResult:
    """Extract text from a raw image via OCR."""
    text, conf = ocr_with_confidence(data)
    page = ExtractedPage(
        page_number=1, text=text, used_ocr=True, ocr_confidence=conf
    )
    low = [1] if conf is not None and conf < 70 else []
    return ExtractionResult(
        pages=[page],
        full_text=text.strip(),
        used_ocr=True,
        mean_ocr_confidence=conf,
        low_confidence_pages=low,
    )


def extract_any(filename: str, data: bytes) -> ExtractionResult:
    """Dispatch to the right extractor based on filename / magic bytes."""
    if _is_pdf(filename, data):
        return extract_pdf(data)
    if _is_image(filename):
        return extract_image(data)
    # Last-ditch: try PDF, then treat as image
    try:
        return extract_pdf(data)
    except Exception:
        return extract_image(data)
