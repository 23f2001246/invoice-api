from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import re
from dateutil import parser

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class InvoiceRequest(BaseModel):
    invoice_text: str


def clean_amount(value):
    value = value.replace(",", "")
    value = re.sub(r"[^\d.]", "", value)
    if value == "":
        return None
    return float(value)


@app.get("/")
def home():
    return {"status": "Running"}


@app.post("/extract")
def extract(req: InvoiceRequest):

    text = req.invoice_text

    result = {
        "invoice_no": None,
        "date": None,
        "vendor": None,
        "amount": None,
        "tax": None,
        "currency": None
    }

    # Invoice Number
    patterns = [
        r"Invoice\s*No[:\s]*([A-Za-z0-9\/\-_]+)",
        r"Invoice\s*#[:\s]*([A-Za-z0-9\/\-_]+)",
        r"Ref[:\s]*([A-Za-z0-9\/\-_]+)"
    ]

    for p in patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            result["invoice_no"] = m.group(1).strip()
            break

    # Vendor
    vendor_patterns = [
        r"Vendor[:\s]*(.+)",
        r"Supplier[:\s]*(.+)",
        r"Seller[:\s]*(.+)",
        r"From[:\s]*(.+)",
        r"Company[:\s]*(.+)"
    ]

    for p in vendor_patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            result["vendor"] = m.group(1).strip()
            break

    # If still not found, use the first meaningful line
    if result["vendor"] is None:
        lines = [line.strip() for line in text.splitlines() if line.strip()]

        skip_words = [
            "invoice",
            "tax invoice",
            "invoice no",
            "date",
            "bill to",
            "subtotal",
            "total",
            "gst",
            "cgst",
            "sgst",
            "igst",
            "currency",
            "client"
        ]

        for line in lines:
            lower = line.lower()
            if not any(word in lower for word in skip_words):
                result["vendor"] = line
                break

    # Date
    date_patterns = [
        r"Date[:\s]*(.+)",
        r"Issued[:\s]*(.+)"
    ]

    for p in date_patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            try:
                result["date"] = parser.parse(m.group(1)).date().isoformat()
            except:
                pass
            break

    # Amount (Subtotal)
    amount_patterns = [
        r"Subtotal.*?([\d,]+(?:\.\d+)?)",
        r"Sub Total.*?([\d,]+(?:\.\d+)?)",
        r"Amount Before Tax.*?([\d,]+(?:\.\d+)?)",
        r"Taxable Value.*?([\d,]+(?:\.\d+)?)",
        r"Net Amount.*?([\d,]+(?:\.\d+)?)",
        r"Amount[:\s]*Rs\.?\s*([\d,]+(?:\.\d+)?)",
        r"Amount[:\s]*₹?\s*([\d,]+(?:\.\d+)?)"
    ]
    
    for p in amount_patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            result["amount"] = clean_amount(m.group(1))
            break

    # Tax
    tax_patterns = [
        r"GST.*?([\d,]+(?:\.\d+)?)",
        r"CGST.*?([\d,]+(?:\.\d+)?)",
        r"SGST.*?([\d,]+(?:\.\d+)?)",
        r"IGST.*?([\d,]+(?:\.\d+)?)",
        r"Tax[:\s]*₹?\s*([\d,]+(?:\.\d+)?)"
    ]
    
    for p in tax_patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            result["tax"] = clean_amount(m.group(1))
            break

    # Currency
    m = re.search(r"Currency[:\s]*([A-Za-z]+)", text, re.IGNORECASE)

    if m:
        result["currency"] = m.group(1).upper()
    else:
        if "₹" in text or "Rs" in text or "INR" in text:
            result["currency"] = "INR"
        elif "$" in text or "USD" in text:
            result["currency"] = "USD"
        elif "EUR" in text or "€" in text:
            result["currency"] = "EUR"

    return result
