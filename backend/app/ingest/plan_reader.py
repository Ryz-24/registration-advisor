"""Turns a plan (PDF or image) into words with positions. Runs only on our server.

Output: a list of pages; each page is a list of words {"text","x0","x1","y","sure"}.
"sure" is how confident the image reader is (always 1.0 for a real PDF).
"""
import io
import math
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


def _read_image(image):
    """One look at a picture: every piece of text with its place and its slope."""
    global _ocr
    with _one_at_a_time:
        if _ocr is None:  # slow to start, so load it once and keep it
            from rapidocr_onnxruntime import RapidOCR
            _ocr = RapidOCR()
        found, _ = _ocr(image)
    words = []
    for box, text, sure in found or []:
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        dx, dy = box[1][0] - box[0][0], box[1][1] - box[0][1]
        words.append({"text": text.strip().translate(DIGITS), "x0": min(xs), "x1": max(xs), "y": sum(ys) / 4,
                      "sure": float(sure), "slope": math.degrees(math.atan2(dy, dx)),
                      "tall": max(ys) - min(ys) > max(xs) - min(xs)})
    return words


def _turn(image, degrees):
    """Turns a picture without cutting its corners off."""
    import cv2
    if degrees % 90 == 0:
        ways = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}
        return cv2.rotate(image, ways[degrees % 360]) if degrees % 360 else image
    h, w = image.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), degrees, 1)
    new_w, new_h = int(h * abs(m[0, 1]) + w * abs(m[0, 0])), int(h * abs(m[0, 0]) + w * abs(m[0, 1]))
    m[0, 2] += (new_w - w) / 2
    m[1, 2] += (new_h - h) / 2
    return cv2.warpAffine(image, m, (new_w, new_h), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))


def _upright(image):
    """Reads the picture; if it lies on its side or is tilted, straightens it and reads again."""
    words = _read_image(image)
    long_ones = [w for w in words if len(w["text"]) >= 6]
    if long_ones and sum(w["tall"] for w in long_ones) > len(long_ones) / 2:
        image = _turn(image, 90)
        words = _read_image(image)
        long_ones = [w for w in words if len(w["text"]) >= 6]
    slopes = sorted(w["slope"] for w in long_ones if abs(w["slope"]) < 45)
    if slopes and abs(slopes[len(slopes) // 2]) > 0.7:
        image = _turn(image, slopes[len(slopes) // 2])
        words = _read_image(image)
    return image, words


def _straighten(words):
    """Removes the last bit of tilt: a course code and its term are on one line."""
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


def _looks_ordinary(words):
    """In the ordinary plan the codes stand left of the terms. The other way
    round, with the same digits, means that the page is upside down."""
    middle = lambda pattern: sorted(w["x0"] for w in words if re.fullmatch(pattern, w["text"]))
    codes, terms = middle(r"\d{9,10}"), middle(r"20\d\d-\d")
    return not (codes and terms) or codes[len(codes) // 2] < terms[len(terms) // 2]


def _looks(images):
    """Reads the same pictures in up to 4 ways, best guess first. A small or
    blurred letter that is lost at one size is often clear at another."""
    import cv2
    first = [_upright(i) for i in images]
    if not all(_looks_ordinary(words) for _, words in first):
        first = [_upright(_turn(image, 180)) for image, _ in first]
    yield [_straighten(words) for _, words in first]
    straight = [image for image, _ in first]

    def sized(image, height):
        scale = height / image.shape[0]
        return cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)

    yield [_straighten(_read_image(sized(i, 1450))) for i in straight]
    yield [_straighten(_read_image(cv2.GaussianBlur(sized(i, 1900), (0, 0), 1.2))) for i in straight]
    if not any(re.fullmatch(r"20\d\d-\d", w["text"]) for _, words in first for w in words):
        yield [_straighten(_read_image(_turn(i, 180))) for i in straight]  # another layout: we could not tell which way is up


def _pdf(raw):
    """(words per page, pictures of pages without text)"""
    import pdfplumber
    with pdfplumber.open(io.BytesIO(raw)) as pdf:
        if len(pdf.pages) > MAX_PAGES:
            raise PlanUnreadable("TOO_MANY_PAGES")
        pages, pictures = [], []
        for page in pdf.pages:
            words = [{"text": clean(w["text"]), "x0": w["x0"], "x1": w["x1"],
                      "y": (w["top"] + w["bottom"]) / 2, "sure": 1.0} for w in page.extract_words()]
            if words:
                pages.append(words)
            else:  # a scanned page saved as PDF
                import numpy as np
                pictures.append(np.array(page.to_image(resolution=150).original.convert("RGB")))
        return pages, pictures


def _picture(raw):
    import cv2
    import numpy as np
    image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)  # also turns phone photos upright
    if image is None:
        raise ValueError("not a picture")
    longest = max(image.shape[:2])
    if longest > 2600:  # a 12-megapixel photo is only slower, not clearer
        image = cv2.resize(image, None, fx=2600 / longest, fy=2600 / longest, interpolation=cv2.INTER_AREA)
    return image


def read_plan_ways(raw: bytes):
    """Yields the plan's pages, read in one or more ways. A PDF with real text
    has only one way; a picture has several."""
    try:
        if raw[:4] == b"%PDF":
            pages, pictures = _pdf(raw)
            if not pictures:
                yield pages
                return
            for look in _looks(pictures):
                yield pages + look
        elif raw[:8] == b"\x89PNG\r\n\x1a\n" or raw[:3] == b"\xff\xd8\xff":
            yield from _looks([_picture(raw)])
        else:
            raise PlanUnreadable("NOT_PDF_OR_IMAGE")
    except PlanUnreadable:
        raise
    except Exception as e:
        raise PlanUnreadable("DAMAGED_FILE") from e


def read_plan(raw: bytes):
    """The first way only."""
    return next(read_plan_ways(raw))
