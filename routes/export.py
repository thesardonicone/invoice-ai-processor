"""
Export Routes
--------------
GET /api/export/csv    — download all invoices as CSV
GET /api/export/excel  — download all invoices as formatted Excel (.xlsx)
"""

import io
from datetime import datetime
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from flask import Blueprint, send_file, request

from models.invoice import Invoice

export_bp = Blueprint("export", __name__)

COLUMNS = [
    "id", "invoice_number", "invoice_date", "vendor_name",
    "gst_number", "gst_amount", "total_amount",
    "confidence_score", "created_at"
]

COLUMN_HEADERS = [
    "ID", "Invoice Number", "Invoice Date", "Vendor Name",
    "GST Number", "GST Amount (₹)", "Total Amount (₹)",
    "OCR Confidence (%)", "Processed At"
]


def _get_dataframe(filters: dict) -> pd.DataFrame:
    """Fetch invoices from DB and return as a pandas DataFrame."""
    query = Invoice.query

    if df := filters.get("date_from"):
        query = query.filter(Invoice.invoice_date >= df)
    if dt := filters.get("date_to"):
        query = query.filter(Invoice.invoice_date <= dt)

    invoices = query.order_by(Invoice.invoice_date.desc()).all()

    rows = []
    for inv in invoices:
        rows.append({
            "id":               inv.id,
            "invoice_number":   inv.invoice_number or "",
            "invoice_date":     inv.invoice_date.isoformat() if inv.invoice_date else "",
            "vendor_name":      inv.vendor_name or "",
            "gst_number":       inv.gst_number or "",
            "gst_amount":       float(inv.gst_amount) if inv.gst_amount else 0.0,
            "total_amount":     float(inv.total_amount) if inv.total_amount else 0.0,
            "confidence_score": round(inv.confidence_score, 1) if inv.confidence_score else 0.0,
            "created_at":       inv.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        })

    df = pd.DataFrame(rows, columns=COLUMNS)
    df.columns = COLUMN_HEADERS
    return df


@export_bp.route("/api/export/csv", methods=["GET"])
def export_csv():
    filters = {
        "date_from": request.args.get("date_from"),
        "date_to":   request.args.get("date_to"),
    }
    df = _get_dataframe(filters)

    buffer = io.StringIO()
    df.to_csv(buffer, index=False)
    buffer.seek(0)

    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    return send_file(
        io.BytesIO(buffer.getvalue().encode("utf-8-sig")),
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"invoices_{timestamp}.csv",
    )


@export_bp.route("/api/export/excel", methods=["GET"])
def export_excel():
    filters = {
        "date_from": request.args.get("date_from"),
        "date_to":   request.args.get("date_to"),
    }
    df = _get_dataframe(filters)

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Invoices")
        ws = writer.sheets["Invoices"]

        # --- Styling ---
        HEADER_FILL  = PatternFill("solid", fgColor="1F4E79")
        HEADER_FONT  = Font(bold=True, color="FFFFFF", size=11)
        TOTAL_FILL   = PatternFill("solid", fgColor="D9E1F2")
        TOTAL_FONT   = Font(bold=True, size=11)
        BORDER_SIDE  = Side(style="thin", color="BFBFBF")
        CELL_BORDER  = Border(
            left=BORDER_SIDE, right=BORDER_SIDE,
            top=BORDER_SIDE,  bottom=BORDER_SIDE
        )

        # Style header row
        for col_num, _ in enumerate(COLUMN_HEADERS, start=1):
            cell = ws.cell(row=1, column=col_num)
            cell.fill   = HEADER_FILL
            cell.font   = HEADER_FONT
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = CELL_BORDER

        # Style data rows + auto-width
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            for cell in row:
                cell.border = CELL_BORDER
                cell.alignment = Alignment(horizontal="left")

        # Auto column width
        for col in ws.columns:
            max_len = max(len(str(c.value or "")) for c in col)
            col_letter = get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = min(max_len + 4, 35)

        # Totals row
        total_row = ws.max_row + 1
        ws.cell(row=total_row, column=1, value="TOTAL")
        ws.cell(row=total_row, column=1).font = TOTAL_FONT

        # GST total (column 6) and Amount total (column 7)
        gst_col    = COLUMN_HEADERS.index("GST Amount (₹)") + 1
        total_col  = COLUMN_HEADERS.index("Total Amount (₹)") + 1

        gst_total   = df["GST Amount (₹)"].sum()
        total_total = df["Total Amount (₹)"].sum()

        for col, val in [(gst_col, gst_total), (total_col, total_total)]:
            cell = ws.cell(row=total_row, column=col, value=round(val, 2))
            cell.font   = TOTAL_FONT
            cell.fill   = TOTAL_FILL
            cell.border = CELL_BORDER

        # Freeze header row
        ws.freeze_panes = "A2"

    buffer.seek(0)
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    return send_file(
        buffer,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"invoices_{timestamp}.xlsx",
    )
