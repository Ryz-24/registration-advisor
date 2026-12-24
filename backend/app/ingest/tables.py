"""Reads and checks the two CSV files the admin uploads: catalog and timetable.

Main idea: read columns BY NAME, never by position, because the files we were
given do not all have the same columns or the same order.
"""
import csv
import io
import re

DAYS = {"sun": "SUN", "mon": "MON", "tue": "TUE", "wed": "WED",
        "thu": "THU", "fri": "FRI", "sat": "SAT"}
CATALOG_NEEDS = {"code", "name", "credits", "prerequisites", "difficulty"}
TIMETABLE_NEEDS = {"code", "name", "credits", "section", "days", "start", "end"}


class FileRejected(Exception):
    """The file cannot be used. `error` is a short code the website translates."""

    def __init__(self, error, params=None, rows=None):
        super().__init__(error)
        self.error, self.params, self.rows = error, params or {}, rows or []


def _read(raw: bytes):
    """Bytes -> (column names, list of rows). Excel in Arabic often saves cp1256."""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):  # "Unicode text" from Excel
        raw = raw.decode("utf-16", errors="replace").encode()
    if raw[:4] in (b"PK\x03\x04", b"%PDF") or b"\x00" in raw[:1000]:
        raise FileRejected("NOT_A_CSV")
    for encoding in ("utf-8-sig", "cp1256"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise FileRejected("NOT_A_CSV")
    first_line = text.split("\n", 1)[0]
    delimiter = max(",;\t", key=first_line.count)
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    if not rows or not any(cell.strip() for cell in rows[0]):
        raise FileRejected("EMPTY_FILE")
    header = [c.strip().lower() for c in rows[0]]
    records = []
    for number, cells in enumerate(rows[1:], start=2):  # row 1 is the header
        if any(c.strip() for c in cells):
            cells += [""] * (len(header) - len(cells))
            records.append((number, {h: c.strip() for h, c in zip(header, cells)}))
    return set(header), records


def _check_columns(columns, needed, expected):
    missing = needed - columns
    if not missing:
        return
    other = "timetable" if expected == "catalog" else "catalog"
    other_needs = TIMETABLE_NEEDS if other == "timetable" else CATALOG_NEEDS
    if other_needs <= columns:
        raise FileRejected("WRONG_FILE_TYPE", {"expected": expected, "looks_like": other})
    raise FileRejected("MISSING_COLUMNS", {"expected": expected, "missing": sorted(missing)})


def _whole(text, low, high):
    """'3' -> 3, or None when it is not a whole number between low and high."""
    m = re.fullmatch(r"(\d{1,3})(?:\.0+)?", text)  # Excel sometimes writes 3 as 3.0
    return int(m[1]) if m and low <= int(m[1]) <= high else None


def _minutes(text):
    """'8:30' or '08:30' -> 510 (minutes after midnight), or None."""
    m = re.fullmatch(r"(\d{1,2}):(\d{2})(?::00)?", text)
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        return None
    return int(m[1]) * 60 + int(m[2])


def _codes(text):
    return [c for c in re.split(r"[|;,\s]+", text) if c]


def read_catalog(raw: bytes):
    """Returns {"courses": {code: course}, "warnings": [...]} or raises FileRejected."""
    columns, records = _read(raw)
    _check_columns(columns, CATALOG_NEEDS, "catalog")
    if not records:
        raise FileRejected("EMPTY_FILE")
    courses, errors, warnings = {}, [], []

    for row, r in records:
        def bad(code, value=""):
            errors.append({"row": row, "error": code, "value": value})

        code, credits = r["code"], _whole(r["credits"], 0, 21)
        difficulty = _whole(r["difficulty"], 1, 5)
        if not re.fullmatch(r"\d{5,12}", code):
            bad("BAD_CODE", code); continue
        if code in courses:
            bad("DUPLICATE_COURSE", code); continue
        if not r["name"]:
            bad("MISSING_NAME", code)
        if credits is None:
            bad("BAD_CREDITS", r["credits"])
        if difficulty is None:
            bad("BAD_DIFFICULTY", r["difficulty"])
        # "90CH" is not a course: it means "90 completed credit hours".
        prereqs, hours_needed = [], 0
        for item in _codes(r["prerequisites"]):
            m = re.fullmatch(r"(\d+)\s*CH", item, re.I)
            if m:
                hours_needed = max(hours_needed, int(m[1]))
            else:
                prereqs.append(item)
        courses[code] = {
            "code": code, "name": r["name"], "credits": credits, "difficulty": difficulty,
            "prerequisites": prereqs, "min_hours": hours_needed,
            "corequisites": _codes(r.get("corequisites", "")),
            "category": r.get("category", ""), "year": _whole(r.get("year", ""), 1, 9),
            "notes": r.get("notes", ""), "row": row}

    for c in courses.values():
        for other in c["prerequisites"] + c["corequisites"]:
            if other not in courses:
                warnings.append({"row": c["row"], "warning": "UNKNOWN_REQUISITE", "value": other})
    if errors:
        raise FileRejected("BAD_ROWS", {"count": len(errors)}, errors)
    return {"courses": courses, "warnings": warnings}


def read_timetable(raw: bytes, courses: dict):
    """Returns {"term", "sections": [...], "warnings"} or raises FileRejected.

    seats: a number, or None when unknown. meetings: [] when the section has no
    time (training, projects). Such a section is kept and clashes with nothing.
    """
    columns, records = _read(raw)
    _check_columns(columns, TIMETABLE_NEEDS, "timetable")
    if not records:
        raise FileRejected("EMPTY_FILE")
    sections, errors, warnings, terms = {}, [], [], set()

    for row, r in records:
        def bad(code, value=""):
            errors.append({"row": row, "error": code, "value": value})

        code, credits = r["code"], _whole(r["credits"], 0, 21)
        if not re.fullmatch(r"\d{5,12}", code):
            bad("BAD_CODE", code); continue
        if not r["section"]:
            bad("MISSING_SECTION", code); continue
        if credits is None:
            bad("BAD_CREDITS", r["credits"])
        seats = None
        if r.get("seats"):
            seats = _whole(r["seats"], 0, 999)
            if seats is None:
                bad("BAD_SEATS", r["seats"])

        meetings, day_names = [], [d for d in re.split(r"[|;,/\s]+", r["days"]) if d]
        if day_names or r["start"] or r["end"]:
            start, end = _minutes(r["start"]), _minutes(r["end"])
            days = [DAYS.get(d.lower()[:3]) for d in day_names]
            if not days or None in days:
                bad("BAD_DAY", r["days"])
            elif start is None or end is None:
                bad("BAD_TIME", f'{r["start"]}-{r["end"]}')
            elif end <= start:
                bad("END_BEFORE_START", f'{r["start"]}-{r["end"]}')
            else:
                meetings = [{"day": d, "start": start, "end": end} for d in days]

        if r.get("term"):
            terms.add(r["term"])
        key = (code, r["section"])
        if key in sections:  # same section on a second line = extra lecture times
            for m in meetings:
                if m not in sections[key]["meetings"]:
                    sections[key]["meetings"].append(m)
            warnings.append({"row": row, "warning": "SECTION_REPEATED", "value": f"{code}/{key[1]}"})
            continue
        known = courses.get(code)
        if known and credits is not None and known["credits"] != credits:
            warnings.append({"row": row, "warning": "CREDITS_DIFFER_FROM_CATALOG", "value": code})
        sections[key] = {"code": code, "section": r["section"], "name": r["name"],
                         "credits": credits, "meetings": meetings, "seats": seats,
                         "room": r.get("room", ""), "department": r.get("department", ""), "instructor": r.get("instructor", ""),
                         "in_catalog": known is not None, "row": row}

    if len(terms) > 1:
        raise FileRejected("MORE_THAN_ONE_TERM", {"terms": sorted(terms)})
    if errors:
        raise FileRejected("BAD_ROWS", {"count": len(errors)}, errors)
    if not any(s["in_catalog"] for s in sections.values()):
        warnings.append({"row": 0, "warning": "NO_COURSE_MATCHES_CATALOG", "value": ""})
    return {"term": next(iter(terms), ""), "sections": list(sections.values()), "warnings": warnings}
