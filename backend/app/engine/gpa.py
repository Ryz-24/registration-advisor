"""GPA and completed hours. Pure arithmetic: no AI, no database.

Each record: {"code", "credits", "grade", "status", "term", "duplicate_of"}
status: passed | failed | withdrawn | incomplete | in_progress | exempt | not_taken
"""
# Guide, article 15. "A+" is not in the guide's scale; the report sample uses it,
# and counting it as 4.0 is what gives that report's printed GPA.
POINTS = {"A+": 4.0, "A": 4.0, "A-": 3.7, "B+": 3.3, "B": 3.0, "B-": 2.7,
          "C+": 2.3, "C": 2.0, "C-": 1.7, "D+": 1.3, "D": 1.0, "F": 0.0}


def is_pass(grade):
    """Article 6: D or higher."""
    return POINTS.get(grade, 0) >= 1.0


def final_records(records):
    """One record per course. Article 12: the LAST grade counts.

    W and I carry no grade, so they never replace an earlier grade.
    """
    last = {}
    ordered = sorted(enumerate(records), key=lambda p: (p[1].get("term") or "", p[0]))
    for _, r in ordered:
        if r.get("duplicate_of"):
            continue  # the same course listed again under its other code
        old = last.get(r["code"])
        if old and r["grade"] not in POINTS and r["status"] != "exempt":
            if r["status"] == "in_progress":
                last[r["code"]] = {**old, "retaking": True}
            continue
        last[r["code"]] = dict(r)
    return last


def summary(records):
    quality = counted = completed = 0
    for r in final_records(records).values():
        if r["grade"] in POINTS and r["status"] != "exempt":
            quality += POINTS[r["grade"]] * r["credits"]
            counted += r["credits"]
        if r["status"] == "exempt" or (r["grade"] in POINTS and is_pass(r["grade"])):
            completed += r["credits"]  # hours count once, even for a repeated course
    # + a tiny amount so 2.835 rounds up like people expect, despite binary fractions
    gpa = int(quality / counted * 100 + 0.5 + 1e-9) / 100 if counted else None
    return {"gpa": gpa, "hours": completed}
