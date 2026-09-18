import base64
import io

import pytesseract
from PIL import Image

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


def run_ocr(image_bytes: bytes) -> str:
    image = Image.open(io.BytesIO(image_bytes))
    return pytesseract.image_to_string(image, lang="eng")


def image_bytes_to_b64(image_bytes: bytes) -> str:
    return base64.b64encode(image_bytes).decode()
