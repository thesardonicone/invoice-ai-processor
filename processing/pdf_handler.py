"""
PDF Handler — converts each PDF page to a PNG image for OCR.
Uses pdf2image (wraps poppler's pdftoppm).
Install poppler:
  Ubuntu/Debian: sudo apt install poppler-utils
  Windows: download from https://github.com/oschwartz10612/poppler-windows
"""

import os
from pdf2image import convert_from_path
from PIL import Image


def pdf_to_images(pdf_path: str, output_dir: str, dpi: int = 300) -> list[str]:
    """
    Convert a PDF to one PNG image per page.

    Args:
        pdf_path:   Path to the PDF file.
        output_dir: Directory to save page images.
        dpi:        Resolution (300 DPI is recommended for OCR).

    Returns:
        List of file paths to the generated page images.
    """
    pages = convert_from_path(pdf_path, dpi=dpi)
    base = os.path.splitext(os.path.basename(pdf_path))[0]
    paths = []

    for i, page in enumerate(pages):
        filename = f"{base}_page_{i + 1}.png"
        out_path = os.path.join(output_dir, filename)
        page.save(out_path, "PNG")
        paths.append(out_path)

    return paths
