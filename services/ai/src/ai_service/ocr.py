import io

import pypdfium2 as pdfium
import pytesseract
from PIL import Image

MAX_PDF_PAGES = 5
PDF_RENDER_SCALE = 300 / 72

SOFTWARE_FINGERPRINTS: dict[str, list[str]] = {
    "tally":  ["TallyPrime", "Tally ERP", "Powered by Tally"],
    "vyapar": ["vyapar.in", "Vyapar"],
    "zoho":   ["Zoho Books", "zoho.com"],
    "busy":   ["BUSY Accounting", "busywin.com"],
}


def detect_software_hint(ocr_text: str) -> str | None:
    if not ocr_text:
        return None
    for name, markers in SOFTWARE_FINGERPRINTS.items():
        if any(m.lower() in ocr_text.lower() for m in markers):
            return name
    return None


def ocr_image(image: Image.Image) -> str:
    return pytesseract.image_to_string(image, lang="eng")


def extract_text(data: bytes, mime_type: str) -> str:
    if mime_type != "application/pdf":
        return ocr_image(Image.open(io.BytesIO(data)))

    pdf = pdfium.PdfDocument(data)
    pages = [pdf[i] for i in range(min(len(pdf), MAX_PDF_PAGES))]
    embedded = "\n".join(page.get_textpage().get_text_range() for page in pages)
    if embedded.strip():
        return embedded
    return "\n".join(ocr_image(page.render(scale=PDF_RENDER_SCALE).to_pil()) for page in pages)
