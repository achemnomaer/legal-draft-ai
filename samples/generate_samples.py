"""Generate three synthetic legal documents for testing LegalDraft AI.

Outputs into this folder:
  - nda.pdf              clean text PDF
  - lease.pdf            text PDF with inconsistent formatting
  - eviction_notice.png  low-contrast scanned-style image (forces OCR path)

Run:  python generate_samples.py
"""
from __future__ import annotations

import os
import textwrap

import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont


HERE = os.path.dirname(os.path.abspath(__file__))


NDA_TEXT = """\
MUTUAL NON-DISCLOSURE AGREEMENT

This Mutual Non-Disclosure Agreement ("Agreement") is entered into as of
March 12, 2024 (the "Effective Date") by and between Aurora Robotics, Inc.,
a Delaware corporation ("Aurora"), and Helios Capital Partners LLC, a
California limited liability company ("Helios"), each a "Party" and together
the "Parties".

1. PURPOSE. The Parties wish to explore a potential business relationship
   relating to Aurora's autonomous warehouse navigation technology
   (the "Purpose").

2. CONFIDENTIAL INFORMATION. "Confidential Information" means any non-public
   information disclosed by one Party (the "Discloser") to the other (the
   "Recipient"), whether orally, in writing, or by inspection of tangible
   objects, that is designated as confidential or that reasonably should be
   understood to be confidential given the nature of the information.

3. OBLIGATIONS. The Recipient shall (a) use Confidential Information solely
   for the Purpose, (b) protect it with at least the same degree of care it
   uses to protect its own confidential information of like importance, and
   in no event less than reasonable care, and (c) not disclose it to any
   third party without the Discloser's prior written consent.

4. TERM. This Agreement shall remain in effect for two (2) years from the
   Effective Date. The confidentiality obligations shall survive for three
   (3) years following termination.

5. NO LICENSE. No license under any patent, copyright, trademark, or trade
   secret is granted under this Agreement.

6. GOVERNING LAW. This Agreement shall be governed by the laws of the State
   of Delaware, without regard to its conflict-of-laws principles.

7. NOTICES. All notices shall be sent to the addresses set forth below or to
   such other address as a Party may designate in writing.

IN WITNESS WHEREOF, the Parties have executed this Agreement as of the
Effective Date.

AURORA ROBOTICS, INC.                       HELIOS CAPITAL PARTNERS LLC
By: /s/ Priya Natarajan                     By: /s/ Marcus Donnelly
Name: Priya Natarajan                       Name: Marcus Donnelly
Title: Chief Executive Officer              Title: Managing Partner
Date: March 12, 2024                        Date: March 12, 2024
"""


LEASE_TEXT = """\
RESIDENTIAL LEASE AGREEMENT

LANDLORD:   Riverbend Properties, LLC
TENANT:     Jordan E. Whitfield

Premises: Apartment 4C, 218 Larkspur Lane, Portland, Oregon 97214


TERM
This lease starts on June 1, 2024 and ends on May 31, 2025. After the
initial term the lease will continue month-to-month unless either party
gives 30 days written notice.

  RENT. The monthly rent is $1,850, due on the first day of each month.
  A late fee of $50 applies after the fifth day. Payments by check should
  be made to Riverbend Properties, LLC.

SECURITY DEPOSIT - $1,850 - refundable subject to deductions for damages
beyond normal wear and tear. Returnable within 31 days of move-out per
Oregon ORS 90.300.

3) UTILITIES. Tenant is responsible for electricity, gas, internet, and
   renter's insurance. Landlord pays for water, sewer, and trash.

4) PETS  one cat permitted with a non-refundable pet fee of $300.
   No dogs.

5. MAINTENANCE: Tenant shall keep the Premises in a clean and sanitary
condition and report needed repairs promptly. Landlord shall make repairs
within a reasonable time after notice.

6.    QUIET ENJOYMENT.    Tenant shall not disturb neighbors and shall
comply with all building rules.

7) ENTRY. Landlord may enter the Premises with at least 24 hours notice
   for inspections, repairs, or to show the unit to prospective tenants.

8. DEFAULT. Failure to pay rent within 8 days of the due date constitutes
   a material default and may result in termination of this lease.

Signed this 18th day of May, 2024.

Landlord: ______________________      Tenant: ______________________
          Camille Ortega                       Jordan E. Whitfield
          Riverbend Properties, LLC
"""


NOTICE_TEXT = """\
NOTICE TO PAY RENT OR QUIT

To: Jordan E. Whitfield
    Apartment 4C, 218 Larkspur Lane
    Portland, Oregon 97214

Date Issued: September 8, 2024

You are hereby notified that rent in the amount of $1,850 for
the month of September 2024 is now past due. You must pay
the full amount owed within seventy-two (72) hours of receipt
of this notice, or vacate and surrender the premises.

Failure to comply will result in legal proceedings to recover
possession of the premises pursuant to Oregon ORS 90.394.

Payment may be tendered at the office of Riverbend Properties,
LLC, 47 Hawthorne Blvd, Suite 200, Portland, OR 97214.

Issued by: Camille Ortega, Managing Agent
           Riverbend Properties, LLC
"""


def write_pdf(path: str, text: str, *, messy: bool = False) -> None:
    """Write ``text`` to a single-page-per-content-block PDF."""
    doc = fitz.open()
    # Use Times if messy, Helvetica otherwise; messy version varies font sizes
    paragraphs = [p for p in text.split("\n\n") if p.strip()]
    page = doc.new_page(width=612, height=792)
    margin_x, margin_y = 54, 60
    cursor_y = margin_y
    for para in paragraphs:
        # Wrap long lines while preserving existing newlines for headings
        wrapped_lines: list[str] = []
        for raw_line in para.splitlines():
            if not raw_line.strip():
                wrapped_lines.append("")
                continue
            wrapped_lines.extend(textwrap.wrap(raw_line, width=88) or [""])
        # Approx height
        line_h = 13
        needed = line_h * (len(wrapped_lines) + 1)
        if cursor_y + needed > 792 - margin_y:
            page = doc.new_page(width=612, height=792)
            cursor_y = margin_y
        for ln in wrapped_lines:
            font = "tiro" if messy and ln.strip().startswith(("1.", "2)", "3)")) else "helv"
            size = 11
            page.insert_text((margin_x, cursor_y), ln, fontsize=size, fontname=font)
            cursor_y += line_h
        cursor_y += 6
    doc.save(path)
    doc.close()


def write_low_contrast_png(path: str, text: str) -> None:
    """Render text as a low-contrast PNG to simulate a scanned notice."""
    W, H = 1100, 1400
    img = Image.new("RGB", (W, H), color=(232, 228, 215))  # off-white paper
    draw = ImageDraw.Draw(img)
    try:
        font_title = ImageFont.truetype("DejaVuSans-Bold.ttf", 30)
        font_body = ImageFont.truetype("DejaVuSans.ttf", 22)
    except Exception:
        font_title = ImageFont.load_default()
        font_body = ImageFont.load_default()

    y = 70
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        font = font_title if i == 0 else font_body
        # low-contrast gray ink
        draw.text((70, y), ln, fill=(70, 65, 55), font=font)
        y += 36 if i == 0 else 30

    # Add some subtle paper grain / noise
    import random

    px = img.load()
    for _ in range(4000):
        x = random.randint(0, W - 1)
        yy = random.randint(0, H - 1)
        r, g, b = px[x, yy]
        d = random.randint(-12, 12)
        px[x, yy] = (
            max(0, min(255, r + d)),
            max(0, min(255, g + d)),
            max(0, min(255, b + d)),
        )

    img.save(path, "PNG")


def main() -> None:
    write_pdf(os.path.join(HERE, "nda.pdf"), NDA_TEXT, messy=False)
    write_pdf(os.path.join(HERE, "lease.pdf"), LEASE_TEXT, messy=True)
    write_low_contrast_png(os.path.join(HERE, "eviction_notice.png"), NOTICE_TEXT)
    print("Wrote nda.pdf, lease.pdf, eviction_notice.png in", HERE)


if __name__ == "__main__":
    main()
