"""Small helpers for comparing Arabic and English text."""
import re

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def plain(text):
    """'الإنذار' and 'الانذار', 'مادة' and 'ماده' become the same."""
    text = text.translate(DIGITS).lower()
    text = re.sub("[\u064B-\u0652\u0670ـ]", "", text)  # vowel marks and stretching
    text = re.sub("[أإآٱ]", "ا", text).replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي")
    return re.sub(r"\s+", " ", re.sub(r"[^\w:.\s]", " ", text)).strip()


def says(text, words):
    """Are these words really in the text?"""
    return bool(plain(words)) and plain(words) in plain(text)
