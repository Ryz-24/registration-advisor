"""The nine rules. check_schedule() is the last gate: every schedule passes
through it before a student sees it, however the schedule was made.

A reason is a CODE plus values, never a sentence. The website writes the
sentence in Arabic or English.
"""
from app.engine import gpa
from app.engine.student import limits
from app.ingest.guide import source

HARD = 4  # difficulty 4 or 5


def reason(guide, rule, code, key=None, ok=False, **params):
    return {"rule": rule, "ok": ok, "code": code, "params": params,
            "source": source(guide, key or rule)}


def clash(a, b):
    """The first lecture time two sections share, or None. 10:30-11:30 and
    11:30-12:30 only touch, so they do not clash."""
    for m in a["meetings"]:
        for n in b["meetings"]:
            if m["day"] == n["day"] and m["start"] < n["end"] and n["start"] < m["end"]:
                return {"day": m["day"], "start": max(m["start"], n["start"]), "end": min(m["end"], n["end"])}
    return None


def prerequisite_reasons(course, student, guide):
    """R1. Returns (reasons, conditional). conditional = it depends on passing a
    course the student is studying now."""
    out, conditional = [], False
    for code in course["prerequisites"]:
        old = student["final"].get(code, {})
        if code in student["passed"]:
            out.append(reason(guide, "R1", "PREREQ_PASSED", "R1_PASS", ok=True, prereq=code,
                              grade=student["passed"][code]))
        elif code in student["in_progress"]:
            conditional = True
            out.append(reason(guide, "R1", "PREREQ_IN_PROGRESS", ok=True, prereq=code))
        elif old.get("grade") in ("F", "W", "I"):
            out.append(reason(guide, "R1", "PREREQ_NOT_PASSED", "R1_GRADE", prereq=code, grade=old["grade"]))
        else:
            out.append(reason(guide, "R1", "PREREQ_NOT_TAKEN", prereq=code))
    need = course["min_hours"]
    if need and student["hours"] < need:
        soon = student["hours"] + student["hours_in_progress"] >= need
        conditional = conditional or soon
        # The hour requirement is written in the catalog, not in the guide.
        out.append({"rule": "R1", "ok": soon, "code": "HOURS_AFTER_THIS_TERM" if soon else "NEEDS_HOURS",
                    "params": {"needed": need, "have": student["hours"]},
                    "source": {"type": "catalog", "row": course["row"]}})
    elif need:
        out.append({"rule": "R1", "ok": True, "code": "HOURS_REACHED",
                    "params": {"needed": need, "have": student["hours"]},
                    "source": {"type": "catalog", "row": course["row"]}})
    return out, conditional


def repeat_reason(code, student, guide):
    """R7. None when the course was never passed."""
    if code not in student["passed"]:
        return None
    grade = student["passed"][code]
    if grade in gpa.POINTS and gpa.POINTS[grade] < gpa.POINTS["C"]:
        return reason(guide, "R7", "MAY_REPEAT", "R7_REPEAT", ok=True, grade=grade)
    return reason(guide, "R7", "ALREADY_PASSED", grade=grade)


def check_schedule(picked, student, courses, guide, approved=False):
    """picked: list of sections; each has "course" = its catalog code.
    Returns every broken rule (an empty list means the schedule is valid)."""
    broken = []

    def add(rule, code, key=None, **params):
        broken.append(reason(guide, rule, code, key, **params))

    codes = [s["course"] for s in picked]
    for code in sorted({c for c in codes if codes.count(c) > 1}):
        add("R8", "TWO_SECTIONS", course=code)
    for s in picked:
        course = courses.get(s["course"])
        if not course or not s.get("offered", True):
            add("R6", "NOT_OFFERED", course=s["course"])
            continue
        broken += [{**r, "params": {**r["params"], "course": s["course"]}}
                   for r in prerequisite_reasons(course, student, guide)[0] if not r["ok"]]
        again = repeat_reason(s["course"], student, guide)
        if again and not again["ok"]:
            add("R7", "ALREADY_PASSED", course=s["course"], grade=again["params"]["grade"])
        for other in course["corequisites"]:
            if other not in codes and other not in student["passed"]:
                add("R2", "COREQ_MISSING", course=s["course"], coreq=other)
        if s["seats"] == 0:
            add("R5", "SECTION_FULL", course=s["course"], section=s["section"])
    for i, a in enumerate(picked):
        for b in picked[i + 1:]:
            shared = clash(a, b)
            if shared:
                add("R3", "TIME_CLASH", course=a["course"], other=b["course"], **shared)

    known = [courses[c] for c in dict.fromkeys(codes) if c in courses]
    hours, limit = sum(c["credits"] for c in known), limits(student)
    if hours < limit["min"]:
        add("R4", "TOO_FEW_HOURS", "R4_MIN", hours=hours, min=limit["min"])
    elif hours > 21:
        add("R4", "ABOVE_21", "R4_TOP", hours=hours, max=21)
    elif hours > limit["top"]:
        if student["probation"]:
            add("R4", "ABOVE_PROBATION_LIMIT", "R4_PROBATION", hours=hours, max=12)
        else:
            add("R4", "GPA_TOO_LOW_FOR_OVERLOAD", "R4_APPROVAL", hours=hours, max=18, gpa=student["gpa"])
    elif hours > limit["max"] and not approved:
        add("R4", "NEEDS_APPROVAL", "R4_APPROVAL", hours=hours)
    hard, most = [c["code"] for c in known if c["difficulty"] >= HARD], 1 if student["probation"] else 2
    if len(hard) > most:
        add("R9", "TOO_MANY_HARD", "R9_PROBATION" if student["probation"] else "R9", courses=hard, max=most)
    return broken
