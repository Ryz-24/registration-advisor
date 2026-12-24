"""Removes who the student is from a text, before anyone else reads it."""
import re

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def _loose(word):
    """Finds the name however it is spelled: أحمد / احمد, فاطمة / فاطمه."""
    out = ""
    for ch in word:
        out += "[أإآا]" if ch in "أإآا" else "[ةه]" if ch in "ةه" else "[ىي]" if ch in "ىي" else re.escape(ch)
    return out


def redact(text, user, keep=()):
    """keep: course codes, which look like long numbers but say nothing about who asks."""
    text = text.translate(DIGITS)
    text = re.sub(r"\S+@\S+", "[email]", text)
    if len(user["username"]) >= 3:
        text = re.sub(re.escape(user["username"]), "[number]", text, flags=re.I)
    words = [w for w in re.split(r"\s+", user["name"].strip()) if len(w) >= 2]
    if words:
        # The whole name first, then each part when it stands as a word (also with و or يا before it).
        text = re.sub(r"\s+".join(_loose(w) for w in words), "[name]", text, flags=re.I)
        for w in words:
            text = re.sub(rf"(?<!\w)([وبل]?){_loose(w)}(?!\w)", r"\1[name]", text, flags=re.I)
    # Any long number, with or without dashes, unless it is a course code.
    return re.sub(r"(?<!\d)\d{4}[- ]?\d{3,}(?!\d)", lambda m: m[0] if m[0] in keep else "[number]", text)
