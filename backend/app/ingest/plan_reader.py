"""Turns a plan (PDF or image) into words with positions. Runs only on our server.

Output: a list of pages; each page is a list of words {"text","x0","x1","y","sure"}.
"sure" is how confident the image reader is (always 1.0 for a real PDF).
"""
import io
import re
import threading
import unicodedata

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫", "01234567890123456789.")
MAX_PAGES = 10
_ocr = None
_one_at_a_time = threading.Lock()


class PlanUnreadable(Exception):
    pass


def clean(text):
    """PDFs store Arabic as drawn shapes, back to front. Make it normal text."""
    # Flip first, normalise second: "لا" is ONE drawn shape, and splitting it
    # before the flip would turn it into "ال".
    if re.search(r"[\u0621-\u064A\uFB50-\uFDFF\uFE70-\uFEFC]", text):
        text = text[::-1]
    text = unicodedata.normalize("NFKC", text)
    return text.replace("ـ", "").translate(DIGITS).strip()


def _from_image(image):
    global _ocr
    with _one_at_a_time:
        if _ocr is None:  # slow to start, so load it once and keep it
            from rapidocr_onnxruntime import RapidOCR
            _ocr = RapidOCR()
        found, _ = _ocr(image)
    words = []
    for box, text, sure in found or []:
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        words.append({"text": text.strip().translate(DIGITS), "x0": min(xs), "x1": max(xs),
                      "y": sum(ys) / 4, "sure": float(sure)})
    return _straighten(words)


def _straighten(words):
    """A photo is often slightly tilted. Measure the tilt from the course codes
    and term numbers, which sit on the same line, and undo it."""
    codes = [w for w in words if re.fullmatch(r"\d{9,10}", w["text"])]
    terms = [w for w in words if re.fullmatch(r"20\d\d-\d", w["text"])]
    slopes = []
    for c in codes:
        near = min(terms, key=lambda t: abs(t["y"] - c["y"]), default=None)
        if near and near["x0"] != c["x0"]:
            slopes.append((near["y"] - c["y"]) / (near["x0"] - c["x0"]))
    if len(slopes) >= 3:
        tilt = sorted(slopes)[len(slopes) // 2]
        for w in words:
            w["y"] -= tilt * w["x0"]
    return words


def read_plan(raw: bytes):
    if raw[:4] == b"%PDF":
        import pdfplumber
        try:
            with pdfplumber.open(io.BytesIO(raw)) as pdf:
                if len(pdf.pages) > MAX_PAGES:
                    raise PlanUnreadable("TOO_MANY_PAGES")
                pages = []
                for page in pdf.pages:
                    words = [{"text": clean(w["text"]), "x0": w["x0"], "x1": w["x1"],
                              "y": (w["top"] + w["bottom"]) / 2, "sure": 1.0}
                             for w in page.extract_words()]
                    if not words:  # a scanned page saved as PDF: read it as a picture
                        import numpy as np
                        picture = page.to_image(resolution=150).original.convert("RGB")
                        words = _from_image(np.array(picture))
                    pages.append(words)
                return pages
        except PlanUnreadable:
            raise
        except Exception as e:
            raise PlanUnreadable("DAMAGED_FILE") from e
    if raw[:8] == b"\x89PNG\r\n\x1a\n" or raw[:3] == b"\xff\xd8\xff":
        try:
            return [_from_image(raw)]
        except Exception as e:
            raise PlanUnreadable("DAMAGED_FILE") from e
    raise PlanUnreadable("NOT_PDF_OR_IMAGE")
