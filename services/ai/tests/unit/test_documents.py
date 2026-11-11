import io

import pytest
from ai_service import ocr
from PIL import Image


def make_text_pdf(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R"
        b" /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref_at = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref_at,
    )
    return out


def make_scanned_pdf(pages: int) -> bytes:
    images = [Image.new("RGB", (200, 100), "white") for _ in range(pages)]
    buf = io.BytesIO()
    images[0].save(buf, format="PDF", save_all=True, append_images=images[1:])
    return buf.getvalue()


def make_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (50, 50), "white").save(buf, format="PNG")
    return buf.getvalue()


def test_pdf_with_text_layer_uses_embedded_text(monkeypatch):
    monkeypatch.setattr(ocr, "ocr_image", lambda image: pytest.fail("OCR should not run"))
    text = ocr.extract_text(make_text_pdf("GSTIN 24AGCPD5109M1ZN"), "application/pdf")
    assert "24AGCPD5109M1ZN" in text


def test_scanned_pdf_falls_back_to_ocr_per_page(monkeypatch):
    monkeypatch.setattr(ocr, "ocr_image", lambda image: "PAGE")
    assert ocr.extract_text(make_scanned_pdf(pages=2), "application/pdf") == "PAGE\nPAGE"


def test_scanned_pdf_ocr_is_capped_at_max_pages(monkeypatch):
    monkeypatch.setattr(ocr, "ocr_image", lambda image: "PAGE")
    text = ocr.extract_text(make_scanned_pdf(pages=ocr.MAX_PDF_PAGES + 2), "application/pdf")
    assert text.count("PAGE") == ocr.MAX_PDF_PAGES


def test_image_is_sent_to_ocr(monkeypatch):
    monkeypatch.setattr(ocr, "ocr_image", lambda image: f"OCR {image.size[0]}")
    assert ocr.extract_text(make_png(), "image/png") == "OCR 50"
