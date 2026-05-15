"""OCR helpers built on pytesseract.

We expose two entrypoints:

- ``ocr_image_bytes`` returns just the text (legacy / convenience).
- ``ocr_with_confidence`` returns ``(text, mean_confidence)`` so the
  ingestion layer can flag pages that came in fuzzy (handwriting, low DPI,
  bad scans). Confidence is the mean of pytesseract's per-word confidence,
  ignoring its sentinel ``-1`` for non-word tokens.
"""
from __future__ import annotations

import io
from typing import Tuple, Union

from PIL import Image


def _open_image(data: bytes) -> "Image.Image":
    img = Image.open(io.BytesIO(data))
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    return img


def _tesseract_not_found_msg() -> str:
    return (
        "Tesseract binary not found on PATH. Install with "
        "`sudo apt install tesseract-ocr` (Linux) or `brew install tesseract` (mac)."
    )


def ocr_with_confidence(data: bytes) -> Tuple[str, float | None]:
    """OCR ``data`` and return ``(text, mean_word_confidence)``.

    ``mean_word_confidence`` is in 0..100 (None if no words detected).
    """
    try:
        import pytesseract
        from pytesseract import Output
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("pytesseract is not installed") from exc

    try:
        img = _open_image(data)
        data_dict = pytesseract.image_to_data(img, output_type=Output.DICT)
    except pytesseract.TesseractNotFoundError as exc:
        raise RuntimeError(_tesseract_not_found_msg()) from exc
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"OCR failed: {exc}") from exc

    words: list[str] = data_dict.get("text", []) or []
    confs_raw = data_dict.get("conf", []) or []
    confs: list[float] = []
    text_parts: list[str] = []
    for w, c in zip(words, confs_raw):
        if not w or not str(w).strip():
            continue
        text_parts.append(str(w))
        try:
            cf = float(c)
            if cf >= 0:
                confs.append(cf)
        except (TypeError, ValueError):
            continue
    text = " ".join(text_parts).strip()
    mean_conf = (sum(confs) / len(confs)) if confs else None
    return text, mean_conf


def ocr_image_bytes(data: bytes) -> str:
    """OCR a raw image byte buffer with pytesseract. Returns just the text.
    Raises ``RuntimeError`` with a helpful message if Tesseract is missing.
    """
    text, _ = ocr_with_confidence(data)
    return text


def ocr_pil_image(img: Union["Image.Image", bytes]) -> str:
    """OCR a PIL image or raw bytes."""
    if isinstance(img, (bytes, bytearray)):
        return ocr_image_bytes(bytes(img))
    try:
        import pytesseract

        return pytesseract.image_to_string(img)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"OCR failed: {exc}") from exc
