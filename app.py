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
    m = re.search(r"Vendor[:\s]*(.+)", text, re.IGNORECASE)
    if m:
        result["vendor"] = m.group(1).strip()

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
    m = re.search(r"Subtotal.*?([\d,]+\.\d+)", text, re.IGNORECASE)
    if m:
        result["amount"] = clean_amount(m.group(1))

    # Tax
    m = re.search(r"(GST|CGST|SGST|IGST).*?([\d,]+\.\d+)", text, re.IGNORECASE)
    if m:
        result["tax"] = clean_amount(m.group(2))

    # Currency
    m = re.search(r"Currency[:\s]*([A-Za-z]+)", text, re.IGNORECASE)

    if m:
        result["currency"] = m.group(1).upper()
    else:
        if "Rs" in text or "₹" in text:
            result["currency"] = "INR"

    return result