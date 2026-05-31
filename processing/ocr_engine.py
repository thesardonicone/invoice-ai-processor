"""
Layer 3 — OCR Engine (Tesseract via pytesseract)
-------------------------------------------------
- PSM 6: Assume a single uniform block of text (good for invoices)
- OEM 3: Use LSTM neural net engine (best accuracy)
- Returns extracted text + average word-level confidence score
"""

import pytesseract
import pandas as pd
from PIL import Image
from config import Config

pytesseract.pytesseract.tesseract_cmd = Config.TESSERACT_CMD


TESSERACT_CONFIG = "--oem 3 --psm 6"


def extract_text(pil_image: Image.Image) -> tuple[str, float]:
    """
    Run Tesseract OCR on a preprocessed PIL image.

    Returns:
        (raw_text, confidence_score)
        confidence_score is the mean word-level confidence (0–100).
    """
    data = pytesseract.image_to_data(
        pil_image,
        config=TESSERACT_CONFIG,
        output_type=pytesseract.Output.DATAFRAME
    )

    data["text"] = data["text"].fillna("").astype(str)
    data["conf"] = pd.to_numeric(data["conf"], errors="coerce").fillna(-1)

    valid = data[(data["conf"] >= 0) & (data["text"].str.strip() != "")]

    if valid.empty:
        raw_text = pytesseract.image_to_string(pil_image, config=TESSERACT_CONFIG)
        return raw_text.strip(), 0.0

    confidence = float(valid["conf"].mean())

    # Build layout-preserving lines using line numbers, which improves regex parsing.
    lines = (
        data[data["text"].str.strip() != ""]
        .groupby(["block_num", "par_num", "line_num"], sort=False)["text"]
        .agg(lambda words: " ".join(words.tolist()))
        .tolist()
    )
    raw_text = "\n".join(lines).strip()

    return raw_text, round(confidence, 2)


def extract_text_from_path(image_path: str) -> tuple[str, float]:
    """Load image from path and run OCR. Returns (text, confidence)."""
    img = Image.open(image_path)
    return extract_text(img)
