# Sample documents

Three synthetic legal documents are provided in this folder for end-to-end
testing of LegalDraft AI:

| File | Description | Tests |
| --- | --- | --- |
| `nda.pdf` | Two-party non-disclosure agreement, clean text PDF. | PDF text extraction, structured field extraction, RAG, drafting. |
| `lease.pdf` | Short residential lease with intentionally inconsistent formatting. | Robustness to messy formatting. |
| `eviction_notice.png` | One-page notice rendered as a low-contrast image. | OCR pipeline (pytesseract fallback). |

Run `python generate_samples.py` from this folder to (re)generate the files.
This requires the backend's Python deps (PyMuPDF + Pillow). All content is
**fictional**.

Pre-generated example outputs (structured fields JSON and a sample case-summary
draft) live in `sample_outputs/`.
