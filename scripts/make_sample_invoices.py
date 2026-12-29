"""Generate three synthetic GST invoices (digital PDF, scanned PDF, photo) for local testing."""
import json
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "samples" / "generated"
BUYER = ("J S ENTERPRISE", "24AALFJ3424A1ZW", "B-20 Maruti Estate, Ahmedabad, Gujarat")

INVOICES = [
    {
        "file": "shiv_tally.pdf",
        "kind": "text_pdf",
        "seller": ("SHIV INDUSTRIES", "24AGCPD5109M1ZN", "Survey No 309, Ahmedabad, Gujarat"),
        "number": "SI0101",
        "date": "2026-11-02",
        "items": [("FERROUS SULPHATE", "28332910", "500", "kgs", "13.50"),
                  ("ZINC SULPHATE", "28332930", "200", "kgs", "42.00")],
        "footer": "Powered by TallyPrime",
    },
    {
        "file": "patel_scanned.pdf",
        "kind": "scanned_pdf",
        "seller": ("PATEL CHEMICALS", "24AAACP1234C1Z5", "GIDC Vatva, Ahmedabad, Gujarat"),
        "number": "PC0458",
        "date": "2026-11-05",
        "items": [("FERROUS SULPHATE", "28332910", "300", "kgs", "14.00"),
                  ("COPPER SULPHATE", "28332500", "50", "kgs", "210.00")],
        "footer": "",
    },
    {
        "file": "mehta_photo.jpg",
        "kind": "photo",
        "seller": ("MEHTA TRADERS", "27AABCM5678D1Z2", "Bhiwandi, Thane, Maharashtra"),
        "number": "MT7781",
        "date": "2026-11-08",
        "items": [("SODIUM BICARBONATE", "28363000", "100", "kgs", "55.00")],
        "footer": "",
    },
]


def totals(inv: dict) -> dict:
    subtotal = sum(Decimal(q) * Decimal(r) for *_, q, _, r in inv["items"])
    inter_state = inv["seller"][1][:2] != BUYER[1][:2]
    tax = (subtotal * Decimal("0.18")).quantize(Decimal("0.01"))
    half = (tax / 2).quantize(Decimal("0.01"))
    cgst, sgst, igst = (Decimal(0), Decimal(0), tax) if inter_state else (half, half, Decimal(0))
    return {"subtotal": subtotal, "cgst": cgst, "sgst": sgst, "igst": igst,
            "total": subtotal + cgst + sgst + igst,
            "supply_type": "inter_state" if inter_state else "intra_state"}


def invoice_lines(inv: dict) -> list[str]:
    t = totals(inv)
    seller, gstin, address = inv["seller"]
    lines = [
        "TAX INVOICE", "",
        f"Seller: {seller}", f"GSTIN: {gstin}", address, "",
        f"Buyer: {BUYER[0]}", f"GSTIN: {BUYER[1]}", BUYER[2], "",
        f"Invoice No: {inv['number']}    Date: {inv['date']}", "",
        "Sl  Description           HSN        Qty      Unit  Rate     Amount",
    ]
    for i, (desc, hsn, qty, unit, rate) in enumerate(inv["items"], 1):
        amount = Decimal(qty) * Decimal(rate)
        lines.append(f"{i:<3} {desc:<21} {hsn:<10} {qty:<8} {unit:<5} {rate:<8} {amount:.2f}")
    lines += ["", f"Taxable Value: {t['subtotal']:.2f}"]
    if t["igst"]:
        lines.append(f"IGST @ 18%: {t['igst']:.2f}")
    else:
        lines += [f"CGST @ 9%: {t['cgst']:.2f}", f"SGST @ 9%: {t['sgst']:.2f}"]
    lines += [f"Invoice Total: {t['total']:.2f}", "", inv["footer"]]
    return lines


def render_image(lines: list[str]) -> Image.Image:
    font = ImageFont.load_default(size=26)
    image = Image.new("RGB", (1240, 120 + 40 * len(lines)), "white")
    draw = ImageDraw.Draw(image)
    for row, text in enumerate(lines):
        draw.text((60, 60 + 40 * row), text, fill="black", font=font)
    return image


def text_pdf(lines: list[str]) -> bytes:
    escaped = [ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for ln in lines]
    body = " T* ".join(f"({ln}) Tj" for ln in escaped)
    stream = f"BT /F1 10 Tf 14 TL 50 790 Td {body} ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R"
        b" /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + obj + b"\nendobj\n"
    xref_at = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1, xref_at,
    )
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    expected = {}
    for inv in INVOICES:
        lines = invoice_lines(inv)
        path = OUT / inv["file"]
        if inv["kind"] == "text_pdf":
            path.write_bytes(text_pdf(lines))
        elif inv["kind"] == "scanned_pdf":
            render_image(lines).save(path, format="PDF", resolution=150)
        else:
            render_image(lines).rotate(1.5, expand=True, fillcolor="white").save(path, quality=85)
        t = totals(inv)
        expected[inv["file"]] = {
            "invoice_number": inv["number"], "invoice_date": inv["date"],
            "seller_gstin": inv["seller"][1], "total_amount": f"{t['total']:.2f}",
            "supply_type": t["supply_type"],
            "items": [{"description": d, "hsn": h, "quantity": q, "unit": u, "rate": r}
                      for d, h, q, u, r in inv["items"]],
        }
        print(f"wrote {path.relative_to(OUT.parent.parent)}")
    (OUT / "expected.json").write_text(json.dumps(expected, indent=2))


if __name__ == "__main__":
    main()
