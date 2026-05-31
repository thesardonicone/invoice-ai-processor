# Intelligent Invoice Processing System

Automated OCR-based document extraction and analytics platform.
Extracts invoice number, GST, date, and total amount from uploaded images or PDFs,
stores structured data in MySQL, and provides a live analytics dashboard with CSV/Excel export.

## Tech Stack

| Layer | Technology |
|---|---|
| Web framework | Flask 3 |
| Image preprocessing | OpenCV |
| OCR | Tesseract (via pytesseract) |
| PDF conversion | pdf2image + poppler |
| Database | MySQL + SQLAlchemy |
| Export | pandas + openpyxl |
| Dashboard | Chart.js + Jinja2 |

## Project Structure

```
invoice-processor/
├── app.py                   # Flask entry point
├── config.py                # Configuration (reads from .env)
├── extensions.py            # Shared Flask extensions
├── requirements.txt
├── .env.example             # Copy to .env and configure
├── models/
│   └── invoice.py           # SQLAlchemy ORM model
├── processing/
│   ├── preprocessor.py      # OpenCV pipeline (grayscale, deskew, threshold, denoise)
│   ├── ocr_engine.py        # Tesseract wrapper with confidence scoring
│   ├── parser.py            # Regex-based field extractor
│   └── pdf_handler.py       # PDF → PNG converter
├── routes/
│   ├── upload.py            # POST /api/upload
│   ├── invoices.py          # GET /api/invoices, /api/analytics
│   ├── export.py            # GET /api/export/csv, /api/export/excel
│   └── dashboard.py         # GET / (serves dashboard HTML)
├── templates/
│   └── dashboard.html       # Full analytics dashboard
└── uploads/                 # Saved invoice files
```

## Setup

### 1. Prerequisites

- Python 3.11+
- MySQL 8+
- Tesseract OCR

**Install Tesseract:**
```bash
# Ubuntu / Debian
sudo apt install tesseract-ocr

# macOS
brew install tesseract

# Windows: download installer from https://github.com/UB-Mannheim/tesseract/wiki
```

**Install poppler (for PDF support):**
```bash
# Ubuntu
sudo apt install poppler-utils

# macOS
brew install poppler

# Windows: download from https://github.com/oschwartz10612/poppler-windows
```

### 2. Python dependencies

```bash
pip install -r requirements.txt
```

### 3. Database setup

```sql
CREATE DATABASE invoice_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 4. Environment variables

```bash
cp .env.example .env
# Edit .env with your MySQL credentials and Tesseract path
```

### 5. Run

```bash
python app.py
# Visit http://localhost:5000
```

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/upload` | Upload invoice image or PDF |
| GET | `/api/invoices` | List invoices (paginated, filterable) |
| GET | `/api/invoices/<id>` | Get single invoice |
| DELETE | `/api/invoices/<id>` | Delete invoice record |
| GET | `/api/analytics` | Summary statistics + monthly breakdown |
| GET | `/api/export/csv` | Download CSV |
| GET | `/api/export/excel` | Download formatted Excel |

## Query parameters for `/api/invoices`

| Param | Type | Description |
|---|---|---|
| page | int | Page number (default 1) |
| per_page | int | Results per page (max 100) |
| vendor | string | Partial vendor name match |
| date_from | YYYY-MM-DD | Filter from date |
| date_to | YYYY-MM-DD | Filter to date |
| min_amount | float | Minimum total amount |
| max_amount | float | Maximum total amount |

## Extracted Fields

- **Invoice number** — matches INV/BILL prefixes and alphanumeric patterns
- **Invoice date** — supports DD/MM/YYYY, DD Mon YYYY, ISO 8601, and more
- **GSTIN** — full 15-character Indian GST number validation
- **GST amount** — CGST + SGST (intra-state) or IGST (inter-state)
- **Total amount** — grand total / amount due / net payable
- **Vendor name** — extracted from invoice letterhead (first meaningful line)
#   i n v o i c e - a i - p r o c e s s o r 

## Features

- OCR-based invoice extraction
- PDF and image support
- Automatic field detection
- GST extraction
- Invoice analytics dashboard
- CSV export
- Excel export
- MySQL storage