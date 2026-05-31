"""
Invoice CRUD + Analytics Routes
---------------------------------
GET  /api/invoices              — paginated list with optional filters
GET  /api/invoices/<id>         — single invoice
DELETE /api/invoices/<id>       — delete record
GET  /api/analytics             — summary statistics
"""

from flask import Blueprint, jsonify, request
from sqlalchemy import func, extract
from datetime import datetime

from extensions import db
from models.invoice import Invoice

invoices_bp = Blueprint("invoices", __name__)


@invoices_bp.route("/api/invoices", methods=["GET"])
def list_invoices():
    """
    Query params:
      page       (int, default 1)
      per_page   (int, default 20, max 100)
      vendor     (str, partial match)
      date_from  (YYYY-MM-DD)
      date_to    (YYYY-MM-DD)
      min_amount (float)
      max_amount (float)
    """
    page     = request.args.get("page",     1,  type=int)
    per_page = min(request.args.get("per_page", 20, type=int), 100)

    query = Invoice.query

    if vendor := request.args.get("vendor"):
        query = query.filter(Invoice.vendor_name.ilike(f"%{vendor}%"))

    if date_from := request.args.get("date_from"):
        query = query.filter(Invoice.invoice_date >= date_from)

    if date_to := request.args.get("date_to"):
        query = query.filter(Invoice.invoice_date <= date_to)

    if min_amt := request.args.get("min_amount", type=float):
        query = query.filter(Invoice.total_amount >= min_amt)

    if max_amt := request.args.get("max_amount", type=float):
        query = query.filter(Invoice.total_amount <= max_amt)

    paginated = query.order_by(Invoice.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return jsonify({
        "invoices":   [i.to_dict() for i in paginated.items],
        "total":      paginated.total,
        "page":       paginated.page,
        "pages":      paginated.pages,
        "per_page":   paginated.per_page,
    })


@invoices_bp.route("/api/invoices/<int:invoice_id>", methods=["GET"])
def get_invoice(invoice_id: int):
    invoice = Invoice.query.get_or_404(invoice_id)
    return jsonify(invoice.to_dict())


@invoices_bp.route("/api/invoices/<int:invoice_id>", methods=["DELETE"])
def delete_invoice(invoice_id: int):
    invoice = Invoice.query.get_or_404(invoice_id)
    db.session.delete(invoice)
    db.session.commit()
    return jsonify({"message": f"Invoice {invoice_id} deleted"}), 200


@invoices_bp.route("/api/analytics", methods=["GET"])
def analytics():
    """
    Returns:
      - total invoices processed
      - total revenue captured
      - total GST captured
      - average confidence score
      - monthly breakdown (last 12 months)
      - top 5 vendors by invoice count
    """
    total_count = Invoice.query.count()

    agg = db.session.query(
        func.sum(Invoice.total_amount).label("total_revenue"),
        func.sum(Invoice.gst_amount).label("total_gst"),
        func.avg(Invoice.confidence_score).label("avg_confidence"),
    ).one()

    # Monthly totals (current year)
    current_year = datetime.utcnow().year
    monthly = db.session.query(
        extract("month", Invoice.invoice_date).label("month"),
        func.count(Invoice.id).label("count"),
        func.sum(Invoice.total_amount).label("revenue"),
        func.sum(Invoice.gst_amount).label("gst"),
    ).filter(
        extract("year", Invoice.invoice_date) == current_year
    ).group_by("month").order_by("month").all()

    monthly_data = [
        {
            "month":   int(r.month),
            "count":   int(r.count),
            "revenue": float(r.revenue or 0),
            "gst":     float(r.gst or 0),
        }
        for r in monthly
    ]

    # Top vendors
    top_vendors = db.session.query(
        Invoice.vendor_name,
        func.count(Invoice.id).label("count"),
        func.sum(Invoice.total_amount).label("total"),
    ).filter(
        Invoice.vendor_name.isnot(None)
    ).group_by(Invoice.vendor_name).order_by(
        func.count(Invoice.id).desc()
    ).limit(5).all()

    vendors_data = [
        {
            "vendor": r.vendor_name,
            "count":  int(r.count),
            "total":  float(r.total or 0),
        }
        for r in top_vendors
    ]

    return jsonify({
        "total_invoices":   total_count,
        "total_revenue":    float(agg.total_revenue or 0),
        "total_gst":        float(agg.total_gst or 0),
        "avg_confidence":   round(float(agg.avg_confidence or 0), 2),
        "monthly_breakdown": monthly_data,
        "top_vendors":      vendors_data,
    })
