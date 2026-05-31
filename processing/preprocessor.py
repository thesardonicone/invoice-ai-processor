"""
Layer 2 — Image Preprocessing (Pillow only — no OpenCV, no NumPy)
------------------------------------------------------------------
Pure Python image processing. Works on Python 3.13+ with zero
C-extension compilation issues.

Steps:
  1. Convert to grayscale
  2. Upscale if too small (better OCR accuracy)
  3. Sharpen edges
  4. Increase contrast (auto-levels)
  5. Binarise with a fixed threshold
"""

from PIL import Image, ImageFilter, ImageEnhance, ImageOps


def _to_grayscale(img: Image.Image) -> Image.Image:
    return img.convert("L")


def _upscale_if_small(img: Image.Image, min_height: int = 1400) -> Image.Image:
    """Upscale small images so Tesseract has enough pixels to work with."""
    w, h = img.size
    if h < min_height:
        scale = min_height / h
        img = img.resize((int(w * scale), min_height), Image.LANCZOS)
    return img


def _sharpen(img: Image.Image) -> Image.Image:
    """Apply an unsharp mask to make text edges crisper."""
    return img.filter(ImageFilter.UnsharpMask(radius=1, percent=150, threshold=3))


def _enhance_contrast(img: Image.Image) -> Image.Image:
    """Stretch contrast so dark ink becomes darker and background lighter."""
    img = ImageOps.autocontrast(img, cutoff=2)
    enhancer = ImageEnhance.Contrast(img)
    return enhancer.enhance(1.5)


def _binarise(img: Image.Image, threshold: int = 150) -> Image.Image:
    """
    Convert grayscale to pure black/white using a fixed threshold.
    Pixels darker than threshold → black (text), lighter → white (background).
    """
    return img.point(lambda p: 0 if p < threshold else 255, "1").convert("L")


def preprocess_to_pil(image_path: str) -> Image.Image:
    """
    Full preprocessing pipeline. Returns a clean PIL Image
    ready for pytesseract.

    Args:
        image_path: Path to the invoice image file (JPG, PNG, TIFF, BMP).

    Returns:
        Preprocessed PIL Image in grayscale mode.
    """
    img = Image.open(image_path)

    # Handle RGBA / palette images (e.g. PNG with transparency)
    if img.mode in ("RGBA", "P", "LA"):
        background = Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
        img = background

    img = _to_grayscale(img)
    img = _upscale_if_small(img)
    img = _sharpen(img)
    img = _enhance_contrast(img)
    img = _binarise(img)
    return img
