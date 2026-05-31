"""
POST /api/upload
-----------------
Accepts an invoice image or PDF, runs the full processing pipeline,
and stores the result in MySQL. Returns extracted fields as JSON.
"""

import os
import hashlib
from flask import Blueprint, request, jsonify, current_app
from werkzeug.utils import secure_filename

from extensions import db
from models.invoice import Invoice
from processing.preprocessor import preprocess_to_pil
from processing.ocr_engine import extract_text
from processing.parser import parse_invoice
from processing.pdf_handler import pdf_to_images

upload_bp = Blueprint("upload", __name__)


def allowed_file(filename: str) -> bool:
    allowed = current_app.config["ALLOWED_EXTENSIONS"]
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed


def file_hash(path: str) -> str:
    """SHA-256 hash of file contents — used for duplicate file detection."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def process_image(image_path: str) -> dict:
    """Run preprocessing → OCR → parsing on a single image file."""
    pil_img          = preprocess_to_pil(image_path)
    raw_text, conf   = extract_text(pil_img)
    fields           = parse_invoice(raw_text)
    fields["raw_text"]         = raw_text
    fields["confidence_score"] = conf
    return fields


def _save_file(upload_dir: str, file) -> str:
    filename = secure_filename(file.filename) or "invoice_upload"
    save_path = os.path.join(upload_dir, filename)
    base, extension = os.path.splitext(filename)
    counter = 1
    while os.path.exists(save_path):
        save_path = os.path.join(upload_dir, f"{base}_{counter}{extension}")
        counter += 1
    file.save(save_path)
    return save_path


def _process_uploaded_file(file, upload_dir: str) -> dict:
    filename = file.filename or "unnamed"
    if not allowed_file(filename):
        return {
            "filename": filename,
            "status": "error",
            "error": "File type not allowed. Use PNG, JPG, TIFF, or PDF.",
        }

    save_path = _save_file(upload_dir, file)
    ext = filename.rsplit(".", 1)[1].lower()

    try:
        if ext == "pdf":
            page_paths = pdf_to_images(save_path, upload_dir)
            if not page_paths:
                return {
                    "filename": filename,
                    "status": "error",
                    "error": "PDF could not be converted to images",
                }

            combined_text = ""
            total_conf = 0.0
            for p in page_paths:
                pil_img = preprocess_to_pil(p)
                text, conf = extract_text(pil_img)
                combined_text += "\n" + text
                total_conf += conf

            avg_conf = round(total_conf / len(page_paths), 2)
            fields = parse_invoice(combined_text)
            fields["raw_text"] = combined_text.strip()
            fields["confidence_score"] = avg_conf
        else:
            fields = process_image(save_path)
    except Exception as e:
        return {
            "filename": filename,
            "status": "error",
            "error": f"Processing failed: {str(e)}",
        }

    inv_num = fields.get("invoice_number")
    if inv_num:
        existing = Invoice.query.filter_by(invoice_number=inv_num).first()
        if existing:
            return {
                "filename": filename,
                "status": "duplicate",
                "message": "Duplicate invoice — already exists in database",
                "existing_id": existing.id,
                "data": existing.to_dict(),
            }

    invoice = Invoice(
        invoice_number   = fields.get("invoice_number"),
        invoice_date     = fields.get("invoice_date"),
        gst_number       = fields.get("gst_number"),
        gst_amount       = fields.get("gst_amount"),
        total_amount     = fields.get("total_amount"),
        vendor_name      = fields.get("vendor_name"),
        raw_text         = fields.get("raw_text"),
        confidence_score = fields.get("confidence_score"),
        file_path        = save_path,
    )
    db.session.add(invoice)
    db.session.commit()

    response_data = invoice.to_dict()
    if fields.get("gst_rate") is not None:
        response_data["gst_rate"] = fields["gst_rate"]

    return {
        "filename": filename,
        "status": "ok",
        "id": invoice.id,
        "message": "Invoice processed and stored successfully",
        "data": response_data,
    }


@upload_bp.route("/api/upload", methods=["POST"])
def upload_invoice():
    files = request.files.getlist("files")
    if not files:
        fallback = request.files.get("file")
        if fallback:
            files = [fallback]

    if not files or all(not f.filename for f in files):
        return jsonify({"error": "No file selected"}), 400

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_dir, exist_ok=True)

    results = []
    for file in files:
        if not file or not file.filename:
            results.append({
                "filename": "",
                "status": "error",
                "error": "Empty file upload skipped",
            })
            continue
        results.append(_process_uploaded_file(file, upload_dir))

    return jsonify({"results": results}), 200
