from datetime import datetime
from extensions import db


class Invoice(db.Model):
    """
    Represents a single processed invoice record.
    invoice_number is unique — used for duplicate detection.
    """
    __tablename__ = "invoices"

    id               = db.Column(db.Integer, primary_key=True, autoincrement=True)
    invoice_number   = db.Column(db.String(100), unique=True, nullable=True)
    invoice_date     = db.Column(db.Date, nullable=True)
    gst_number       = db.Column(db.String(20), nullable=True)
    gst_amount       = db.Column(db.Numeric(12, 2), nullable=True)
    total_amount     = db.Column(db.Numeric(12, 2), nullable=True)
    vendor_name      = db.Column(db.String(200), nullable=True)
    raw_text         = db.Column(db.Text, nullable=True)
    confidence_score = db.Column(db.Float, nullable=True)
    file_path        = db.Column(db.String(255), nullable=True)
    created_at       = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id":               self.id,
            "invoice_number":   self.invoice_number,
            "invoice_date":     self.invoice_date.isoformat() if self.invoice_date else None,
            "gst_number":       self.gst_number,
            "gst_amount":       float(self.gst_amount) if self.gst_amount else None,
            "total_amount":     float(self.total_amount) if self.total_amount else None,
            "vendor_name":      self.vendor_name,
            "confidence_score": round(self.confidence_score, 2) if self.confidence_score else None,
            "file_path":        self.file_path,
            "created_at":       self.created_at.isoformat(),
        }
