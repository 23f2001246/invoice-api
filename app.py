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


def search_patterns(text, patterns):
    for p in patterns:
        m = re.search(p, text, re.IGNORECASE | re.MULTILINE)
        if m:
            return m.group(1).strip()
    return None


@app.get("/")
def home():
    return {"status": "running"}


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

    # ---------------- Invoice Number ----------------

    invoice_patterns = [
        r"Invoice\s*No\.?\s*[:#]?\s*([A-Za-z0-9\-_/]+)",
        r"Invoice\s*#\s*[:#]?\s*([A-Za-z0-9\-_/]+)",
        r"Invoice\s*ID\s*[:#]?\s*([A-Za-z0-9\-_/]+)",
        r"Reference\s*[:#]?\s*([A-Za-z0-9\-_/]+)",
        r"Ref\s*[:#]?\s*([A-Za-z0-9\-_/]+)"
    ]

    result["invoice_no"] = search_patterns(text, invoice_patterns)

    # ---------------- Date ----------------

    date_patterns = [
        r"Date\s*:\s*(.+)",
        r"Issue\s*Date\s*:\s*(.+)",
        r"Issued\s*:\s*(.+)",
        r"Invoice\s*Date\s*:\s*(.+)"
    ]

    d = search_patterns(text, date_patterns)

    if d:
        try:
            result["date"] = parser.parse(d).date().isoformat()
        except:
            pass

    # ---------------- Vendor ----------------

    vendor_patterns = [
        r"Vendor\s*:\s*(.+)",
        r"Supplier\s*:\s*(.+)",
        r"Seller\s*:\s*(.+)",
        r"From\s*:\s*(.+)",
        r"Company\s*:\s*(.+)"
    ]

    result["vendor"] = search_patterns(text, vendor_patterns)

    if result["vendor"] is None:

        lines = [x.strip() for x in text.splitlines() if x.strip()]

        ignore = [
            "invoice",
            "tax invoice",
            "invoice no",
            "date",
            "bill to",
            "subtotal",
            "total",
            "cgst",
            "sgst",
            "igst",
            "gst",
            "amount",
            "currency",
            "client"
        ]

        for line in lines:

            l = line.lower()

            if any(word in l for word in ignore):
                continue

            if len(line) < 3:
                continue

            result["vendor"] = line
            break

    # ---------------- Amount ----------------

    amount_patterns = [

        r"Subtotal[^0-9]*?(?:Rs\.?|₹|\$)?\s*([\d,]+(?:\.\d+)?)",
        r"Sub\s*Total[^0-9]*?(?:Rs\.?|₹|\$)?\s*([\d,]+(?:\.\d+)?)",
        r"Amount\s*Before\s*Tax[^0-9]*?(?:Rs\.?|₹|\$)?\s*([\d,]+(?:\.\d+)?)",
        r"Taxable\s*Value[^0-9]*?(?:Rs\.?|₹|\$)?\s*([\d,]+(?:\.\d+)?)",
        r"Net\s*Amount[^0-9]*?(?:Rs\.?|₹|\$)?\s*([\d,]+(?:\.\d+)?)",
        r"Amount\s*:\s*(?:Rs\.?|₹|\$)?\s*([\d,]+(?:\.\d+)?)"

    ]

    a = search_patterns(text, amount_patterns)

    if a:
        result["amount"] = clean_amount(a)

    # ---------------- Tax ----------------

    tax_patterns = [

        r"(?:GST|CGST|SGST|IGST)[^:\n]*:\s*(?:Rs\.?|₹|\$)?\s*([\d,]+(?:\.\d+)?)",
        r"Tax\s*Amount[^:\n]*:\s*(?:Rs\.?|₹|\$)?\s*([\d,]+(?:\.\d+)?)",
        r"Tax[^:\n]*:\s*(?:Rs\.?|₹|\$)?\s*([\d,]+(?:\.\d+)?)"

    ]

    t = search_patterns(text, tax_patterns)

    if t:
        result["tax"] = clean_amount(t)

    # ---------------- Currency ----------------

    cur = search_patterns(
        text,
        [
            r"Currency\s*:\s*([A-Za-z]+)"
        ]
    )

    if cur:

        result["currency"] = cur.upper()

    else:

        if "₹" in text or "Rs" in text or "INR" in text:
            result["currency"] = "INR"

        elif "$" in text or "USD" in text:
            result["currency"] = "USD"

        elif "EUR" in text or "€" in text:
            result["currency"] = "EUR"

    return result
