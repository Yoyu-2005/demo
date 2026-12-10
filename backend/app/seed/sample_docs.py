"""Generate the sample PDFs for the live demo, plus the manifest the mock provider reads.

`python -m app.seed.sample_docs`. Dates are relative to the day of generation.
"""

import hashlib
import io
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.ai.mock import MANIFEST
from app.core import clock
from app.core.config import get_settings
from app.core.money import format_date, format_inr

GOLDEN_LINES = [
    {"description": "Front bumper", "category": "PLASTIC", "amount_paise": 2_000_000},
    {"description": "Headlamp assembly", "category": "GLASS", "amount_paise": 1_500_000},
    {"description": "Bonnet", "category": "METAL", "amount_paise": 3_000_000},
    {"description": "Labour", "category": "LABOUR", "amount_paise": 2_000_000},
]

TITLES = {
    "REPAIR_INVOICE": "TAX INVOICE - MOTOR REPAIRS",
    "DRIVING_LICENCE": "DRIVING LICENCE",
    "FIR": "FIRST INFORMATION REPORT",
    "RC": "CERTIFICATE OF REGISTRATION",
}


def _printable(name: str, value: Any) -> str:
    if value is None:
        return "-"
    if name.endswith("_paise"):
        return format_inr(value).replace("₹", "Rs. ")  # the built-in PDF font has no rupee glyph
    if name in ("invoice_date", "valid_until", "date"):
        return format_date(date.fromisoformat(value))
    return str(value)


def render_pdf(doc_type: str, fields: dict[str, Any], footer: str = "Sample document for demonstration") -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4, invariant=1)  # invariant: same input, same bytes
    _, height = A4
    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawString(50, height - 60, TITLES[doc_type])
    pdf.line(50, height - 72, 545, height - 72)
    y = height - 100
    for name, value in fields.items():
        if name == "line_items":
            continue
        label = name.removesuffix("_paise").replace("_", " ").title()
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(50, y, f"{label}:")
        pdf.setFont("Helvetica", 11)
        pdf.drawString(200, y, _printable(name, value))
        y -= 22
    if fields.get("line_items"):
        y -= 12
        pdf.setFont("Helvetica-Bold", 11)
        for x, heading in ((50, "Item"), (300, "Part type"), (450, "Amount")):
            pdf.drawString(x, y, heading)
        pdf.setFont("Helvetica", 11)
        for item in fields["line_items"]:
            y -= 20
            pdf.drawString(50, y, item["description"][:45])
            pdf.drawString(300, y, item["category"].title())
            pdf.drawString(450, y, _printable("amount_paise", item["amount_paise"]))
    pdf.setFont("Helvetica-Oblique", 8)
    pdf.drawString(50, 40, footer)
    pdf.save()
    return buffer.getvalue()


def sample_set(today: date) -> dict[str, tuple[str, dict[str, Any]]]:
    """File name -> (document type, fields). Use an incident date of `today - 5` with these."""
    incident = today - timedelta(days=5)
    invoice = {
        "garage_name": "Sri Balaji Motors, Indiranagar",
        "invoice_number": "SBM-4417",
        "invoice_date": (incident + timedelta(days=2)).isoformat(),
        "vehicle_reg": "KA01AB1234",
        "customer_name": "Priya Sharma",
        "line_items": GOLDEN_LINES,
        "total_paise": sum(item["amount_paise"] for item in GOLDEN_LINES),
    }
    return {
        "invoice_clean.pdf": ("REPAIR_INVOICE", invoice),
        "invoice_mismatch.pdf": (
            "REPAIR_INVOICE",
            invoice | {"vehicle_reg": "KA01AB1284", "invoice_number": "SBM-4418"},
        ),
        "fir_sample.pdf": (
            "FIR",
            {
                "fir_number": "0231/2026",
                "date": (incident + timedelta(days=1)).isoformat(),
                "vehicle_reg": "KA01AB1234",
                "complainant_name": "Priya Sharma",
                "police_station": "Indiranagar Police Station, Bengaluru",
            },
        ),
        "dl_sample.pdf": (
            "DRIVING_LICENCE",
            {
                "holder_name": "Priya Sharma",
                "licence_number": "KA0120180012345",
                "valid_until": date(today.year + 6, 3, 31).isoformat(),
            },
        ),
        "rc_sample.pdf": (
            "RC",
            {"owner_name": "Priya Sharma", "vehicle_reg": "KA01AB1234", "make_model": "Hyundai Creta"},
        ),
    }


def generate(directory: str | Path | None = None, today: date | None = None) -> Path:
    target = Path(directory or get_settings().sample_docs_dir)
    target.mkdir(parents=True, exist_ok=True)
    manifest_path = target / MANIFEST
    # Keep earlier entries so documents generated on a previous day are still recognised.
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    for filename, (doc_type, fields) in sample_set(today or clock.today()).items():
        data = render_pdf(doc_type, fields)
        (target / filename).write_bytes(data)
        manifest[hashlib.sha256(data).hexdigest()] = {
            "filename": filename,
            "doc_type": doc_type,
            "fields": fields,
            "confidence": {name: 0.97 for name in fields},
        }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return target


if __name__ == "__main__":
    print(f"Sample documents written to {generate().resolve()}")
