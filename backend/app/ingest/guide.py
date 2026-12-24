"""Splits the registration guide into articles, and finds exact quotes in it."""
import re


def read_guide(raw: bytes):
    """Returns {number: {"number","title","page","sentences": [...]}}."""
    articles, page, current = {}, None, None
    for line in raw.decode("utf-8-sig").splitlines():
        line = line.strip()
        marker = re.match(r"<!--\s*page:\s*(\d+)\s*-->", line)
        title = re.match(r"#+\s*المادة\s+(\d+)\s*[:：]\s*(.+)", line)
        if marker:
            page = int(marker[1])
        elif title:
            current = {"number": int(title[1]), "title": title[2], "page": page, "sentences": []}
            articles[current["number"]] = current
        elif line.startswith("#"):
            current = None  # a chapter title ends the article above it
        elif line and current:
            # Cut only after a full stop followed by a space, so "3.0" stays whole.
            current["sentences"] += [s for s in re.split(r"(?<=\.)\s+(?=\D)", line) if s]
    return articles


# For each reason: the article, and words that must be in the sentence we quote.
QUOTES = {
    "R1": (6, "قبل أن ينجح في متطلبها"), "R1_PASS": (6, "تقدير D أو أعلى"), "R1_GRADE": (6, "F وW وI"),
    "R2": (7, "يجب تسجيل المتطلب المتزامن"), "R3": (9, "تتعارض مواعيد"),
    "R4_MIN": (3, "لا يجوز أن يقل"), "R4_GRADUATING": (3, "المتوقع تخرجه"),
    "R4_MAX": (4, "الحد الأعلى للعبء الدراسي للطالب غير"), "R4_APPROVAL": (4, "بموافقة المرشد"),
    "R4_TOP": (4, "في أي حال"), "R4_PROBATION": (5, "كحد أقصى"),
    "R5": (10, "اكتملت سعتها"), "R6": (8, "غير مطروحة"),
    "R7": (12, "بتقدير C أو أعلى"), "R7_REPEAT": (12, "أقل من C"),
    "R8": (10, "أكثر من شعبة واحدة"), "R9": (11, "أكثر من مادتين"), "R9_PROBATION": (11, "أكثر من مادة واحدة"),
}


def source(guide, key):
    """The exact sentence from the guide, or None. Never a made-up quote."""
    number, words = QUOTES[key]
    in_order = [guide[number]] if number in guide else []
    in_order += [a for n, a in sorted(guide.items()) if n != number]  # a new guide may renumber
    for article in in_order:
        for sentence in article["sentences"]:
            if words in sentence:
                return {"type": "guide", "article": article["number"], "page": article["page"], "quote": sentence}
    return None
