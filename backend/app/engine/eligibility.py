"""What can I take? One status for every catalog course, with reasons."""
import re

from app.engine.rules import prerequisite_reasons, reason, repeat_reason

ORDER = ["allowed", "conditional", "blocked", "not_offered", "in_progress", "requirement_complete", "passed"]


def same_name(text):
    """'الرياضيات المتقطعة' and 'رياضيات متقطعة' become equal."""
    text = re.sub("[أإآ]", "ا", text).replace("ة", "ه").replace("ى", "ي").replace("ئ", "ي").replace("ء", "")
    words = re.sub(r"[()/،,\-]", " ", text).split()
    return " ".join(w[2:] if w.startswith("ال") and len(w) > 4 else w for w in words)


def sections_by_course(sections, courses):
    """Returns (offered, elsewhere).

    offered: catalog code -> sections the student can choose from.
    elsewhere: catalog code -> same-name courses that belong to ANOTHER
    department. We mention those but never put them in a schedule.
    """
    offered, elsewhere = {}, {}
    ours = {s["department"] for s in sections if s["in_catalog"] and s.get("department")}
    for s in sections:
        if s["in_catalog"]:
            offered.setdefault(s["code"], []).append({**s, "course": s["code"], "other_code": None})
    names = {}
    for code, c in courses.items():
        names.setdefault(same_name(c["name"]), []).append(code)
    for s in sections:
        match = names.get(same_name(s["name"]), []) if not s["in_catalog"] else []
        if len(match) != 1 or any(x["other_code"] is None for x in offered.get(match[0], [])):
            continue
        if s.get("department") and s["department"] not in ours:
            elsewhere.setdefault(match[0], {})[s["code"]] = s["department"]
        else:
            offered.setdefault(match[0], []).append({**s, "course": match[0], "other_code": s["code"]})
    return offered, elsewhere


def eligibility(student, courses, sections, guide):
    offered, elsewhere = sections_by_course(sections, courses)
    result = {}
    for code, course in courses.items():
        reasons, conditional = prerequisite_reasons(course, student, guide)
        again, open_ = repeat_reason(code, student, guide), offered.get(code, [])
        group = student["group_of"].get(code)
        item = {"code": code, "name": course["name"], "credits": course["credits"],
                "difficulty": course["difficulty"], "note": course["notes"], "group": group, "repeat": False}

        if again and not again["ok"]:
            status, reasons = "passed", [again]
        elif code in student["in_progress"]:
            status = "in_progress"
            reasons = [{"rule": None, "ok": False, "code": "STUDYING_NOW", "params": {}, "source": {"type": "plan"}}]
        else:
            bad = [r for r in reasons if not r["ok"]]
            if again:
                item["repeat"] = True
                reasons = [again] + reasons
            if not open_:
                status = "not_offered"
                reasons = [reason(guide, "R6", "NOT_OFFERED")] + bad
                for other, department in sorted(elsewhere.get(code, {}).items()):
                    reasons.append({"rule": "R6", "ok": False, "code": "SAME_NAME_OTHER_DEPARTMENT",
                                    "params": {"other_code": other, "department": department},
                                    "source": {"type": "timetable"}})
            elif group and "اختياري" in same_name(group) and student["group_left"].get(group) == 0:
                status = "requirement_complete"
                reasons = [{"rule": None, "ok": False, "code": "REQUIREMENT_COMPLETE",
                            "params": {"group": group}, "source": {"type": "plan"}}]
            elif bad:
                status = "blocked"
            elif all(s["seats"] == 0 for s in open_):
                status = "blocked"
                reasons.append(reason(guide, "R5", "ALL_SECTIONS_FULL"))
            else:
                status = "conditional" if conditional else "allowed"
                if not course["prerequisites"] and not course["min_hours"]:
                    reasons.append({"rule": "R1", "ok": True, "code": "NO_PREREQUISITE", "params": {},
                                    "source": {"type": "catalog", "row": course["row"]}})
                other = next((s["other_code"] for s in open_ if s["other_code"]), None)
                if other:
                    reasons.append({"rule": "R6", "ok": True, "code": "OFFERED_UNDER_OTHER_CODE",
                                    "params": {"other_code": other, "timetable_credits": open_[0]["credits"]},
                                    "source": {"type": "timetable", "row": open_[0]["row"]}})
        result[code] = {**item, "status": status, "reasons": reasons}

    # R2: a course whose corequisite can't be taken can't be taken either.
    changed = True
    while changed:
        changed = False
        for code, item in result.items():
            if item["status"] not in ("allowed", "conditional"):
                continue
            for other in courses[code]["corequisites"]:
                if other in student["passed"]:
                    continue
                if result.get(other, {}).get("status") not in ("allowed", "conditional"):
                    item["status"], changed = "blocked", True
                    item["reasons"] = [reason(guide, "R2", "COREQ_NOT_AVAILABLE", coreq=other)] + item["reasons"]
                    break
                if not any(r["code"] == "TAKE_WITH" and r["params"]["coreq"] == other for r in item["reasons"]):
                    item["reasons"].append(reason(guide, "R2", "TAKE_WITH", ok=True, coreq=other))
    return sorted(result.values(), key=lambda i: (ORDER.index(i["status"]), i["repeat"], i["code"]))
