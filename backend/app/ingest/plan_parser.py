"""Words with positions -> courses, grades, and questions for the student.

Every course is found by its code. The words beside the code give hours, grade
and term. The student's name and number are never returned from here.
"""
import re

from app.engine import gpa

GRADES = set(gpa.POINTS)
ARABIC = {"أ": "A", "ا": "A", "ب": "B", "ج": "C", "د": "D", "ه": "F"}
SEASONS = {"الأول": 1, "الاول": 1, "الثاني": 2, "الصيفي": 3}
LOOKALIKE = str.maketrans("OoQIl|SsBZz", "00011155822")
CODE = re.compile(r"(?=(?:.*\d){5})[0-9OoQIl|SsBZz]{7,11}")
SURE_ENOUGH = 0.6


def read_grade(text):
    """'B-', 'ب-', 'تدرس/ه', 'معفى***' -> (grade, status), or None if it is no grade."""
    t = re.sub(r"[*$\s]", "", text)
    if "معفى" in t:
        return "", "exempt"
    if t == "ناجح":
        return "P", "exempt"
    if "تدرس" in t:  # a letter beside it is the old grade of a course being retaken
        rest = t.replace("تدرس", "").strip("/")
        old = read_grade(rest) if rest else None
        return (old[0] if old else ""), "in_progress"
    if len(t) == 2 and t[0] in "+-":
        t = t[1] + t[0]
    t = ARABIC.get(t[:1], t[:1].upper()) + t[1:]  # "b+" and "B+" are the same grade: no question
    if t in GRADES:
        return t, "passed" if gpa.is_pass(t) else "failed"
    return {"W": ("W", "withdrawn"), "I": ("I", "incomplete"), "P": ("P", "exempt")}.get(t)


def _lines(words):
    """Group words into lines, top to bottom. The allowed wobble grows with page size."""
    gap = max(3.0, max((w["x1"] for w in words), default=0) / 110)
    lines = []
    for w in sorted(words, key=lambda w: w["y"]):
        if lines and w["y"] - lines[-1]["y"] <= lines[-1]["gap"]:
            lines[-1]["words"].append(w)
        else:
            lines.append({"y": w["y"], "gap": gap, "words": [w]})
    return lines


def _code_columns(pages):
    """The x positions where course codes line up. A lone number elsewhere (the
    university number, an 'equivalent' code) is not in a column."""
    groups = []
    for w in (w for page in pages for w in page if CODE.fullmatch(w["text"])):
        middle, width = (w["x0"] + w["x1"]) / 2, w["x1"] - w["x0"]
        for g in groups:
            if abs(g["x"] - middle) < width * 0.6:
                g["n"] += 1
                break
        else:
            groups.append({"x": middle, "n": 1, "width": width})
    most = max((g["n"] for g in groups), default=0)
    return sorted((g for g in groups if g["n"] >= max(1, most * 0.25)), key=lambda g: g["x"])


def _is_hours(w):
    return re.fullmatch(r"\d", w["text"]) is not None


def _term(words):
    for w in words:
        m = re.fullmatch(r"(20\d\d)-([1-3S])", w["text"])
        if m:
            return m[0], [w]
    year = next((w for w in words if re.fullmatch(r"20\d\d", w["text"])), None)
    season = next((w for w in words if w["text"] in SEASONS), None)
    if year and season:
        return f'{year["text"]}-{SEASONS[season["text"]]}', [year, season]
    return "", []


def _read_row(beside, code_word):
    """Hours, grade and term from the words beside a code, nearest first."""
    beside = sorted(beside, key=lambda w: abs(w["x0"] - code_word["x0"]))
    term, term_words = _term(beside)
    rest = [w for w in beside if w not in term_words]
    # Names contain digits too ("Calculus 1"), so hours = the LAST single digit
    # that comes before the grade.
    spots = [i for i, w in enumerate(rest) if _is_hours(w)]
    row = {"credits": None, "grade": "", "status": "not_taken", "term": term, "raw_grade": "", "sure": 1.0}
    if not spots:
        if term:  # a course with a term WAS taken: never drop its grade silently
            grades = [w for w in rest if read_grade(w["text"])]
            row["status"] = "unclear"  # becomes a question; the hours come from the catalog
            if grades:
                row["grade"], row["status"] = read_grade(grades[-1]["text"])
                row["raw_grade"], row["sure"] = grades[-1]["text"], grades[-1]["sure"]
        return row
    row["credits"] = int(rest[spots[-1]]["text"])
    after = rest[spots[-1] + 1:]
    if after:
        raw = "".join(w["text"] for w in after)
        row["raw_grade"], row["sure"] = raw, min(w["sure"] for w in after)
        found = read_grade(raw)
        row["grade"], row["status"] = found if found else ("", "unclear")
    elif term:
        row["status"] = "unclear"  # a term but no readable grade
    return row


def _printed(lines):
    """The GPA and hours printed on the plan, so we can compare."""
    for line in lines:
        ordered = sorted(line["words"], key=lambda w: -w["x0"])  # Arabic: right to left
        for i, w in enumerate(ordered):
            m = re.search(r"(?<!\d)([0-4]\.\d\d)", w["text"])
            if m:
                for later in ordered[i + 1:]:
                    h = re.match(r":?(\d{1,3})(?!\d)", later["text"])
                    if h:
                        # A plan never has 300 hours: that is a misread sign, so do not compare it.
                        return {"gpa": float(m[1]), "hours": int(h[1]) if int(h[1]) < 300 else None}
                return {"gpa": float(m[1]), "hours": None}
    return {"gpa": None, "hours": None}


def _closest(code, courses):
    """Catalog codes that differ from this one by a look-alike or a single digit."""
    fixed = code.translate(LOOKALIKE)
    if fixed in courses:
        return [fixed]

    def near(a, b):
        if len(a) == len(b):
            return sum(x != y for x, y in zip(a, b)) == 1
        if abs(len(a) - len(b)) != 1:
            return False
        short, long = sorted((a, b), key=len)
        return any(long[:i] + long[i + 1:] == short for i in range(len(long)))

    return sorted(c for c in courses if near(fixed, c))[:4]


def parse_plan(pages, courses):
    """Returns {"courses","questions","printed","computed","groups","ignored"}."""
    columns = _code_columns(pages)
    if not columns:
        return review([], [], {"gpa": None, "hours": None}, courses)
    found, groups, ignored, printed = [], [], [], {"gpa": None, "hours": None}
    group = None

    for page in pages:
        lines = _lines(page)
        if printed["gpa"] is None:
            printed = _printed(lines)

        def column_of(w):
            middle = (w["x0"] + w["x1"]) / 2
            return next((i for i, c in enumerate(columns) if abs(c["x"] - middle) < c["width"] * 0.6), None)

        # Is the information to the right of the code, or to the left (Arabic)?
        anchors = [w for w in page if CODE.fullmatch(w["text"]) and column_of(w) is not None]
        left_most = min((w["x0"] for w in anchors), default=0)
        arabic_order = any(w["x1"] < left_most and _is_hours(w) for w in page)
        height = 5 if not anchors else max(5, (anchors[0]["x1"] - anchors[0]["x0"]) / 8)
        first_row_y = min((w["y"] for w in anchors), default=0)
        used, events = set(), []

        for line in lines:  # section titles such as "المتطلب: ... عدد الساعات : 9"
            text = [w["text"] for w in sorted(line["words"], key=lambda w: -w["x0"])]
            joined = " ".join(text)
            numbers = [int(t) for t in text if re.fullmatch(r"\d{1,3}", t)]
            if "المتطلب" in [t.strip(":") for t in text] and numbers:
                name = joined.split("عدد")[0].replace("المتطلب", "").strip(" :")
                events.append((line["y"], {"name": name, "required": numbers[0], "outside": False}))
            elif "خارج" in joined and "الخطة" in joined:
                events.append((line["y"], {"name": joined, "required": None, "outside": True}))

        rows_here = []
        for a in sorted(anchors, key=lambda w: (round(w["y"] / height), -w["x0"])):
            col = column_of(a)
            if arabic_order:
                low = columns[col - 1]["x"] + columns[col - 1]["width"] / 2 if col else -1
                inside = lambda w, low=low, a=a: low <= w["x0"] and w["x1"] <= a["x0"] + 1
            else:
                high = columns[col + 1]["x"] - columns[col + 1]["width"] / 2 if col + 1 < len(columns) else 1e9
                inside = lambda w, high=high, a=a: w["x0"] >= a["x1"] - 1 and w["x1"] <= high
            beside = [w for w in page if w is not a and abs(w["y"] - a["y"]) <= height and inside(w)]
            row = _read_row([w for w in beside if not CODE.fullmatch(w["text"])], a)
            if row["credits"] is None and not row["term"]:
                continue  # a number, but not a course line
            used.add(id(a)); used.update(id(w) for w in beside)
            row.update(code=a["text"], code_sure=a["sure"], y=a["y"], inside=inside, equivalent=None)
            for y, g in events:
                if y <= a["y"]:
                    group = g
            row["group"] = group
            rows_here.append(row)

        # "مك 8810042001": the same course under another code, written under the row.
        for w in page:
            if CODE.fullmatch(w["text"]) and id(w) not in used and w["y"] >= first_row_y - height:
                above = [r for r in rows_here if r["inside"](w) and -height <= w["y"] - r["y"] <= height * 8]
                if above:
                    max(above, key=lambda r: r["y"])["equivalent"] = w["text"]
                    used.add(id(w))
        for _, g in events:
            if g not in groups:
                groups.append(g)
        for line in lines:  # long text that is not part of a course row is only text
            text = " ".join(w["text"] for w in sorted(line["words"], key=lambda w: -w["x0"]) if id(w) not in used)
            if line["y"] in {y for y, _ in events}:
                continue
            if rows_here and line["y"] > first_row_y and len(re.findall(r"[^\W\d_]{2,}", text)) >= 6:
                ignored.append(text)
        found += rows_here

    raw = [{k: v for k, v in r.items() if k not in ("y", "inside", "code_sure")} for r in found]
    return review(raw, groups, printed, courses, ignored=ignored)


def review(raw, groups, printed, courses, settled=(), ignored=()):
    """Rows as read -> courses + the questions that are still open.

    Runs again after every answer, so one answer can close several questions.
    settled: ids of questions the student answered with "it is fine as it is".
    The questions are kept few: things with only one possible meaning are fixed
    silently, look-alike codes are asked once together, and the totals are
    compared only when nothing else is open.
    """
    result, questions, lookalikes = [], [], []

    def ask(kind, row=None, tag="", **more):
        name = "-".join(str(x) for x in (kind, row, tag) if x not in (None, ""))
        if name not in settled:
            questions.append({"id": name, "type": kind, "row": row, **more})

    if not raw:
        ask("NO_COURSES_FOUND")
    in_plan = {r["code"] for r in raw if not (r["group"] or {}).get("outside")}
    for n, r in enumerate(raw, start=1):
        course = courses.get(r["code"])
        outside = bool((r["group"] or {}).get("outside"))
        twin = r["equivalent"] if outside and r["equivalent"] in in_plan else None
        if not course and not twin:
            fixed, near = r["code"].translate(LOOKALIKE), _closest(r["code"], courses)
            harmless = r["group"] and r["status"] in ("exempt", "in_progress", "not_taken") and not near
            if fixed != r["code"] and fixed in courses and "CODE_LOOKALIKE-no" not in settled:
                lookalikes.append({"row": n, "read": r["code"], "code": fixed, "name": courses[fixed]["name"]})
            elif not (harmless and r["code"].isdigit()):  # e.g. a remedial course the catalog does not list
                ask("CODE_UNCLEAR" if near else "CODE_UNKNOWN", n, read=r["code"],
                    options=[{"code": c, "name": courses[c]["name"]} for c in near])
        if r["status"] == "unclear" or (r["raw_grade"] and r["sure"] < SURE_ENOUGH):
            ask("GRADE_UNCLEAR", n, read=r["raw_grade"], options=[g for g in gpa.POINTS if g != "A+"] + ["W", "I"])
        if course and r["credits"] is not None and r["credits"] != course["credits"]:
            ask("CREDITS_DIFFER", n, printed=r["credits"], catalog=course["credits"])
        result.append({"row": n, "code": r["code"], "name": course["name"] if course else "",
                       "credits": course["credits"] if course else (r["credits"] or 0),
                       "grade": r["grade"], "status": r["status"], "term": r["term"],
                       "group": (r["group"] or {}).get("name", ""), "duplicate_of": twin,
                       "equivalent": r["equivalent"]})
    if lookalikes:
        questions.insert(0, {"id": "CODE_LOOKALIKE", "type": "CODE_LOOKALIKE", "row": None, "items": lookalikes})

    seen = {}  # the same course twice in the same term is not a repeat
    for c in result:
        if c["status"] != "not_taken" and not c["duplicate_of"]:
            key = (c["code"], c["term"])
            if key in seen:
                ask("SAME_TERM_TWICE", c["row"], other_row=seen[key], read=c["code"])
            seen.setdefault(key, c["row"])

    computed = gpa.summary(result)
    if not questions:
        if printed["gpa"] is None and printed["hours"] is None:
            ask("NO_PRINTED_TOTALS")
        for what in ("gpa", "hours"):
            if printed[what] is not None and computed[what] is not None and abs(printed[what] - computed[what]) > 0.001:
                ask("TOTAL_DIFFERS", tag=f"{what}-{computed[what]}", what=what,
                    printed=printed[what], computed=computed[what])
    return {"courses": result, "questions": questions, "printed": printed, "computed": computed,
            "groups": groups, "ignored": list(ignored), "raw": raw, "settled": sorted(settled)}


def _doubt(plan):
    """How unsure are we? Smaller is better; (False, 0, 0, ...) is perfect.
    A total we could not read counts like a wrong one: it proves nothing."""
    printed, computed = plan["printed"], plan["computed"]
    unproven = sum(printed[k] is None or computed[k] != printed[k] for k in ("gpa", "hours"))
    return (not plan["courses"], unproven, len(plan["questions"]), -len(plan["courses"]))


def _fill_gaps(best, others, courses):
    """A grade lost in one reading may be clear in another. It is used only when
    both totals then match the printed plan; otherwise the student is asked."""
    raw = [dict(r) for r in best["raw"]]
    for r in raw:
        if r["status"] != "unclear" and r["sure"] >= SURE_ENOUGH:
            continue
        for other in others:
            same = [x for x in other["raw"] if (x["code"], x["term"]) == (r["code"], r["term"])
                    and x["grade"] and x["sure"] >= SURE_ENOUGH]
            if len(same) == 1:
                r.update({k: same[0][k] for k in ("grade", "status", "raw_grade", "sure")})
                break
    filled = review(raw, best["groups"], best["printed"], courses, ignored=best["ignored"])
    return filled if _doubt(filled)[:3] == (False, 0, 0) else best


def best_plan(ways, courses):
    """Tries each way of reading until one has no open question and its totals
    match the printed ones. Otherwise keeps the least doubtful one, and the
    student gets the questions."""
    best, all_plans = None, []
    for pages in ways:
        plan = parse_plan(pages, courses)
        all_plans.append(plan)
        if best is None or _doubt(plan) < _doubt(best):
            best = plan
        if len(all_plans) > 1 and _doubt(best)[:3] != (False, 0, 0):
            best = _fill_gaps(best, all_plans, courses)
        if _doubt(best)[:3] == (False, 0, 0):
            break
    return best


class BadAnswer(Exception):
    pass


def answer(draft, question_id, value, courses):
    """Apply one answer and return the plan with the questions that are left."""
    q = next((q for q in draft["questions"] if q["id"] == question_id), None)
    if q is None:
        raise BadAnswer("QUESTION_NOT_OPEN")
    raw, settled = [dict(r) for r in draft["raw"]], set(draft["settled"])
    row = raw[q["row"] - 1] if q["row"] else None
    kind = q["type"]
    if kind == "CODE_LOOKALIKE" and value in ("yes", "no"):
        if value == "yes":
            for item in q["items"]:
                raw[item["row"] - 1]["code"] = item["code"]
        else:
            settled.add("CODE_LOOKALIKE-no")
    elif kind in ("CODE_UNCLEAR", "CODE_UNKNOWN") and value in courses:
        wrong = row["code"]
        for r in raw:  # the same misread code elsewhere is the same mistake
            if r["code"] == wrong:
                r["code"] = value
    elif kind == "GRADE_UNCLEAR" and isinstance(value, str) and read_grade(value):
        row["grade"], row["status"] = read_grade(value)
        row["raw_grade"], row["sure"] = value, 1.0
    elif kind in ("CODE_UNCLEAR", "CODE_UNKNOWN", "SAME_TERM_TWICE") and value == "remove":
        del raw[q["row"] - 1]
        settled.clear()  # row numbers moved
    elif value == "keep" and kind in ("CODE_UNKNOWN", "CREDITS_DIFFER", "SAME_TERM_TWICE",
                                      "NO_PRINTED_TOTALS", "TOTAL_DIFFERS"):
        settled.add(question_id)
    else:
        raise BadAnswer("ANSWER_NOT_ALLOWED")
    return review(raw, draft["groups"], draft["printed"], courses, settled, draft["ignored"])


def edit(draft, change, courses):
    """The student corrects a row we were sure about: {"row","code"/"grade"/"remove"}
    or adds one we missed: {"add": {"code","grade","term"}}."""
    raw, settled = [dict(r) for r in draft["raw"]], set(draft["settled"])
    new = change.get("add")
    if new:
        grade = read_grade(str(new.get("grade", "")))
        if new.get("code") not in courses or not grade:
            raise BadAnswer("ANSWER_NOT_ALLOWED")
        if any(r["code"] == new["code"] and r["status"] != "not_taken" for r in raw):
            raise BadAnswer("COURSE_ALREADY_IN_PLAN")
        term = str(new.get("term", ""))
        raw.append({"code": new["code"], "credits": courses[new["code"]]["credits"], "grade": grade[0],
                    "status": grade[1], "term": term if re.fullmatch(r"20\d\d-[1-3S]", term) else "",
                    "raw_grade": new["grade"], "sure": 1.0, "equivalent": None, "group": None})
    else:
        n = change.get("row")
        if not isinstance(n, int) or not 1 <= n <= len(raw):
            raise BadAnswer("ROW_NOT_FOUND")
        if change.get("remove"):
            del raw[n - 1]
            settled.clear()
        elif change.get("code") in courses:
            raw[n - 1]["code"] = change["code"]
        elif change.get("grade") and read_grade(str(change["grade"])):
            raw[n - 1]["grade"], raw[n - 1]["status"] = read_grade(str(change["grade"]))
            raw[n - 1].update(raw_grade=change["grade"], sure=1.0)
        else:
            raise BadAnswer("ANSWER_NOT_ALLOWED")
    return review(raw, draft["groups"], draft["printed"], courses, settled, draft["ignored"])
