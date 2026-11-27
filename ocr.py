import os
import re

import pytesseract
from PIL import Image, ImageOps

# Windows par Tesseract is folder mein install hota hai
TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if os.path.exists(TESSERACT_PATH):
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH


def read_image(file):
    """Return (text, error)."""
    if not file.filename.lower().endswith((".png", ".jpg", ".jpeg")):
        return "", "Only PNG, JPG or JPEG images are allowed."
    try:
        image = Image.open(file.stream)
        if image.format not in ("PNG", "JPEG"):
            return "", "This file is not a valid PNG or JPG image."
        image = ImageOps.exif_transpose(image).convert("L")
        # Small text is read better after enlarging
        if image.width < 1500:
            scale = 1500 / image.width
            if image.height * scale <= 10000:
                image = image.resize((1500, int(image.height * scale)))
        text = pytesseract.image_to_string(image, timeout=30)
    except Exception:
        return "", "Could not read this image. Try a clearer screenshot."

    # Join a line with the previous one when it continues the same sentence
    text = re.sub(r"(?<![.!?:\n])\n(?=[a-z])", " ", text).strip()
    if not text:
        return "", "No text was found in this image."
    return text, ""