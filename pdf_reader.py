import io
import re

import pymupdf
import pytesseract
from PIL import Image

import ocr  # sets the Tesseract path

MAX_PAGES = 10      # pages that will be read
MAX_OCR_PAGES = 3   # scanned pages that will be read with OCR


def read_pdf(file):
    """Return (text, error, note)."""
    data = file.stream.read()
    if not data.startswith(b"%PDF"):
        return "", "This file is not a valid PDF.", ""
    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass:
                return "", "Password protected PDF is not supported.", ""
            total = doc.page_count
            parts = []
            ocr_used = 0
            skipped = 0
            for number in range(min(total, MAX_PAGES)):
                page = doc[number]
                text = page.get_text().strip()
                # Very little text usually means a scanned page
                if len(text) < 30 and page.get_images():
                    if ocr_used < MAX_OCR_PAGES:
                        pix = page.get_pixmap(dpi=200)
                        image = Image.open(io.BytesIO(pix.tobytes("png")))
                        text = pytesseract.image_to_string(image, timeout=30).strip()
                        ocr_used += 1
                    else:
                        skipped += 1
                parts.append(text)
    except Exception:
        return "", "Could not read this PDF. Try another file.", ""

    text = "\n\n".join(p for p in parts if p)
    text = re.sub(r"(?<![.!?:\n])\n(?=[a-z])", " ", text).strip()
    if not text:
        return "", "No text was found in this PDF.", ""

    note = ""
    if total > MAX_PAGES:
        note += f" Only the first {MAX_PAGES} of {total} pages were read."
    if ocr_used:
        note += f" OCR was used on {ocr_used} scanned page(s)."
    if skipped:
        note += f" {skipped} scanned page(s) were not read."
    return text, "", note