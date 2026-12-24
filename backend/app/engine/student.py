"""Everything the rules need to know about one student, from the confirmed plan."""
from app.engine import gpa

DEGREE_HOURS = 132  # article 17


def make_student(records, groups=()):
    final = gpa.final_records(records)
    totals = gpa.summary(records)
    passed, in_progress = {}, set()
    for code, r in final.items():
        names = [code] + ([r["equivalent"]] if r.get("equivalent") else [])
        if r["status"] == "in_progress" or r.get("retaking"):
            in_progress.update(names)
        elif r["status"] == "exempt" or (r["grade"] in gpa.POINTS and gpa.is_pass(r["grade"])):
            passed.update({n: r["grade"] for n in names})

    # Requirement groups (only some plans print them). Hours in progress count
    # as used, as they do in the university's own report.
    group_of, used = {}, {}
    for r in final.values():
        if r.get("group"):
            group_of[r["code"]] = r["group"]
            if r["code"] in passed or r["code"] in in_progress:
                used[r["group"]] = used.get(r["group"], 0) + r["credits"]
    left = {g["name"]: max(0, g["required"] - used.get(g["name"], 0))
            for g in groups if not g["outside"] and g["required"]}

    now = sum(final[c]["credits"] for c in in_progress if c in final)
    return {"final": final, "gpa": totals["gpa"], "hours": totals["hours"],
            "passed": passed, "in_progress": in_progress, "hours_in_progress": now,
            "probation": totals["gpa"] is not None and totals["gpa"] < 2.0,
            "group_of": group_of, "group_left": left,
            "to_graduate": sum(left.values()) if left else max(0, DEGREE_HOURS - totals["hours"] - now)}


def limits(student):
    """Article 3, 4, 5: the hours this student may take in a main term."""
    lowest = min(12, student["to_graduate"]) or 12
    if student["probation"]:
        return {"min": lowest, "max": 12, "top": 12, "key": "R4_PROBATION"}
    top = 21 if (student["gpa"] or 0) >= 3.0 else 18
    return {"min": lowest, "max": 18, "top": top, "key": "R4_MAX"}
