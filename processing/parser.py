"""
Layer 4 — Invoice Field Parser (Regex)
---------------------------------------
Extracts structured fields from raw OCR text:
  - Invoice number
  - Invoice date
  - GST number (GSTIN)
  - GST amount (CGST + SGST or IGST)
  - Total amount
  - Vendor name (best-effort, first non-empty line)
"""

import re
from datetime import datetime, date
from typing import Optional


# ---------------------------------------------------------------------------
# Helper: clean up common OCR character substitution errors
# ---------------------------------------------------------------------------

def _normalize_text(text: str) -> str:
    text = text.replace("\r", "\n")
    text = re.sub(r"[ \t\f\v]+", " ", text)
    return text.strip()


def _clean_numeric_text(value: str) -> str:
    mapping = str.maketrans({
        "O": "0", "D": "0", "I": "1", "L": "1", "l": "1",
        "S": "5", "B": "8", "Z": "2",
    })
    return value.translate(mapping)


# ---------------------------------------------------------------------------
# Invoice number
# ---------------------------------------------------------------------------

INVOICE_NUMBER_PATTERNS = [
    r"\bInvoice\s*No\.?\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-/_\.]{2,40})\b",
    r"\bInvoice\s*(?:Number|No|Ref|ID)\.?\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-/_\.]{2,40})\b",
    r"\b(?:Tax\s+Invoice|Invoice)\s*(?:No|#)\.?\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-/_\.]{2,40})\b",
    r"\b(?:Bill|Order|PO)\s*(?:No|#|Ref)\.?\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-/_\.]{2,40})\b",
    r"\bINV[-/]?\d{3,}[A-Z0-9]*\b",
    r"\bBILL[-/]?\d{3,}[A-Z0-9]*\b",
    r"\bPO[-/]?\d{3,}[A-Z0-9]*\b",
]

INVOICE_FALLBACK_LABELS = [
    "invoice no", "invoice number", "bill no", "bill number",
    "inv no", "inv#", "invoice ref", "ref no", "invoice id"
]


def _extract_label_value(line: str, labels: list[str]) -> Optional[str]:
    lower = line.lower()
    if not any(label in lower for label in labels):
        return None
    parts = re.split(r"[:\-]", line, maxsplit=1)
    if len(parts) < 2:
        return None
    value = parts[1].strip()
    if value and value.upper() not in {"INVOICE", "BILL", "TAX", "INV", "PO", "KARNATAKA"}:
        return value
    return None


def extract_invoice_number(text: str) -> Optional[str]:
    normalized = _normalize_text(text)
    upper = normalized.upper()

    for pattern in INVOICE_NUMBER_PATTERNS:
        match = re.search(pattern, upper, re.IGNORECASE)
        if match:
            candidate = match.group(1).strip()
            if candidate.upper() not in {"INVOICE", "BILL", "TAX", "INV", "PO", "KARNATAKA"}:
                return candidate

    for line in normalized.splitlines():
        if value := _extract_label_value(line, INVOICE_FALLBACK_LABELS):
            return value

    return None


# ---------------------------------------------------------------------------
# Invoice date
# ---------------------------------------------------------------------------

DATE_PATTERNS = [
    # DD/MM/YYYY or DD-MM-YYYY
    (r"\b(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})\b", "%d/%m/%Y"),
    # DD Mon YYYY  e.g. 12 May 2024
    (r"\b(\d{1,2})\s+([A-Za-z]{3,9})\s+(\d{4})\b", "%d %B %Y"),
    # Mon DD, YYYY  e.g. May 12, 2024
    (r"\b([A-Za-z]{3,9})\s+(\d{1,2}),?\s+(\d{4})\b", "%B %d %Y"),
    # YYYY-MM-DD (ISO)
    (r"\b(\d{4})[/\-](\d{1,2})[/\-](\d{1,2})\b", "%Y/%m/%d"),
]

DATE_LABEL_RE = re.compile(
    r"(?:invoice\s*date|date\s*of\s*invoice|bill\s*date|date)[:\s]+(.{5,20})",
    re.IGNORECASE
)

def _parse_date_string(s: str) -> Optional[date]:
    s = s.strip().rstrip(".")
    formats = [
        "%d/%m/%Y", "%d-%m-%Y", "%d %B %Y", "%d %b %Y",
        "%B %d %Y", "%b %d %Y", "%Y/%m/%d", "%Y-%m-%d",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None

def extract_date(text: str) -> Optional[date]:
    # First: look near a date label
    label_match = DATE_LABEL_RE.search(text)
    if label_match:
        candidate = label_match.group(1)
        parsed = _parse_date_string(candidate)
        if parsed:
            return parsed

    # Fallback: scan entire text for any recognisable date
    for pattern, _ in DATE_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            parsed = _parse_date_string(match.group(0))
            if parsed:
                return parsed
    return None


# ---------------------------------------------------------------------------
# GST number (GSTIN — India)
# ---------------------------------------------------------------------------

GSTIN_RE = re.compile(
    r"\b(\d{2}[-\s]*[A-Z]{5}[-\s]*\d{4}[-\s]*[A-Z][A-Z\d][-\s]*Z?[-\s]*[A-Z\d])\b",
    re.IGNORECASE,
)

GST_RATE_RE = re.compile(r"\b(\d{1,2}(?:\.\d{1,2})?)\s*%")


def extract_gst_number(text: str) -> Optional[str]:
    match = GSTIN_RE.search(text)
    if not match:
        return None
    gstin = re.sub(r"[-\s]", "", match.group(1).upper())
    if len(gstin) != 15:
        return None
    return gstin


def extract_gst_rate(text: str, total_amount: Optional[float] = None, gst_amount: Optional[float] = None) -> Optional[float]:
    for line in text.splitlines():
        if any(token in line.lower() for token in ["gst", "tax", "igst", "cgst", "sgst", "gst rate"]):
            match = GST_RATE_RE.search(line)
            if match:
                return round(float(match.group(1)), 2)

    match = GST_RATE_RE.search(text)
    if match:
        return round(float(match.group(1)), 2)

    if total_amount and gst_amount:
        taxable = total_amount - gst_amount
        if taxable > 0:
            implied_rate = gst_amount / taxable * 100
            if 1 <= implied_rate <= 50:
                return round(implied_rate, 2)

    return None


# ---------------------------------------------------------------------------
# Amount helpers
# ---------------------------------------------------------------------------

AMOUNT_RE = re.compile(r"[\u20b9₹$£€]?\s*([0-9][0-9,]*(?:\.\d{1,2})?)")


def _find_amounts(line: str) -> list[float]:
    amounts = []
    for match in AMOUNT_RE.findall(line.replace("₹", "")):
        parsed = _parse_amount(match)
        if parsed is not None:
            amounts.append(parsed)
    return amounts


def _parse_amount(s: str) -> Optional[float]:
    cleaned = _clean_numeric_text(s)
    cleaned = re.sub(r"[^0-9.]", "", cleaned)
    if cleaned.count(".") > 1:
        cleaned = cleaned.replace(".", "", cleaned.count(".") - 1)
    try:
        return float(cleaned)
    except ValueError:
        return None


def _find_amount_near_label(text: str, *labels: str) -> Optional[float]:
    lines = text.splitlines()
    for line in lines:
        lower = line.lower()
        if any(excl in lower for excl in ["gstin", "fssai", "hsn", "order no", "place of supply", "pan", "phone", "email"]):
            continue
        if any(lbl in lower for lbl in labels):
            amounts = _find_amounts(line)
            if amounts:
                return amounts[-1]
    return None


def _find_largest_amount(text: str) -> Optional[float]:
    amounts = []
    for line in text.splitlines():
        amounts.extend(_find_amounts(line))
    return max(amounts) if amounts else None


# ---------------------------------------------------------------------------
# GST amount
# ---------------------------------------------------------------------------

def extract_gst_amount(text: str, total_amount: Optional[float] = None) -> Optional[float]:
    igst = _find_amount_near_label(text, "igst")
    if igst:
        return igst

    cgst = _find_amount_near_label(text, "cgst")
    sgst = _find_amount_near_label(text, "sgst", "utgst")
    if cgst and sgst:
        return round(cgst + sgst, 2)
    if cgst:
        return cgst
    if sgst:
        return sgst

    gst_val = _find_amount_near_label(text, "gst amount", "tax amount", "gst")
    if gst_val and total_amount and gst_val > total_amount:
        return None
    return gst_val


# ---------------------------------------------------------------------------
# Total amount
# ---------------------------------------------------------------------------

def extract_total_amount(text: str) -> Optional[float]:
    labels = [
        "grand total", "total amount", "amount due",
        "net payable", "total payable", "invoice total",
        "balance due", "total",
    ]
    candidate = _find_amount_near_label(text, *labels)
    if candidate and candidate > 0:
        return candidate
    return _find_largest_amount(text)


# ---------------------------------------------------------------------------
# Vendor name (best-effort)
# ---------------------------------------------------------------------------

def extract_vendor_name(text: str) -> Optional[str]:
    """
    Attempt to extract vendor name from invoice header content.
    Prefers explicit seller labels, then falls back to the first likely company name.
    """
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    label_keys = ["seller name", "order delivered from", "sold by", "vendor", "supplier"]

    for line in lines:
        lower = line.lower()
        if any(label in lower for label in label_keys):
            parts = re.split(r"[:\-]", line, maxsplit=1)
            if len(parts) > 1:
                vendor = parts[1].strip()
                if vendor and not any(skip in vendor.lower() for skip in ["gst", "fssai", "phone", "email", "order delivered"]):
                    return vendor

    skip_keywords = [
        "invoice", "tax", "gstin", "gst", "bill", "date", "amount",
        "total", "qty", "description", "address", "phone", "tel",
        "email", "website", "gst no", "gst number", "customer", "ship to",
        "supplier", "page", "terms", "due", "payable", "amount due",
    ]

    for line in lines[:12]:
        if len(line) < 5:
            continue
        lower = line.lower()
        if any(keyword in lower for keyword in skip_keywords):
            continue
        if re.search(r"\d{6,}", line):
            continue
        if re.match(r"^[\W\d]+$", line):
            continue
        if len(line) <= 3:
            continue
        return line

    for line in lines[:6]:
        if len(line) > 4 and not re.search(r"\d", line):
            return line

    return None


# ---------------------------------------------------------------------------
# Master parser
# ---------------------------------------------------------------------------

def parse_invoice(raw_text: str) -> dict:
    """
    Extract all invoice fields from raw OCR text.

    Returns:
        dict with keys: invoice_number, invoice_date, gst_number,
                        gst_amount, total_amount, vendor_name
    """
    normalized = _normalize_text(raw_text)
    total_amount = extract_total_amount(normalized)
    gst_amount = extract_gst_amount(normalized, total_amount)
    gst_rate   = extract_gst_rate(normalized, total_amount, gst_amount)

    if gst_amount and total_amount and gst_amount > total_amount:
        gst_amount = None

    return {
        "invoice_number": extract_invoice_number(normalized),
        "invoice_date":   extract_date(normalized),
        "gst_number":     extract_gst_number(normalized),
        "gst_rate":       gst_rate,
        "gst_amount":     gst_amount,
        "total_amount":   total_amount,
        "vendor_name":    extract_vendor_name(normalized),
    }
