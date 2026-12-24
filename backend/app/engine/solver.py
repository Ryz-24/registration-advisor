"""Builds up to 3 schedules. No randomness and no clock: the same request on the
same data always gives the same answer.

A wish is {"type": ..., ...}. The same types work as a condition (never broken)
or a preference (may be broken, with a reason):
  day_off(day)  no_start_between(from,to)  not_before(time)  not_after(time)
  include(course)  exclude(course)  credits(value)  few_gaps()      times = minutes
"""
from itertools import combinations

from app.engine.eligibility import eligibility, sections_by_course
from app.engine.rules import HARD, check_schedule, clash, reason
from app.engine.student import limits

MOST_BUNDLES, MOST_SETS, MOST_STEPS = 18, 300, 4000


def fits(section, wish):
    """Does this one section respect this one wish?"""
    kind, times = wish["type"], section["meetings"]
    if kind == "day_off":
        return all(m["day"] != wish["day"] for m in times)
    if kind == "no_start_between":
        return all(not wish["from"] <= m["start"] <= wish["to"] for m in times)
    if kind == "not_before":
        return all(m["start"] >= wish["time"] for m in times)
    if kind == "not_after":
        return all(m["end"] <= wish["time"] for m in times)
    if kind == "exclude":
        return section["course"] != wish["course"]
    return True


def _bundles(items, courses, student):
    """Courses that must be taken together (a lecture and its lab) become one."""
    can, done, out = {i["code"]: i for i in items}, set(), []
    for code in sorted(can):
        if code in done:
            continue
        group, todo = set(), [code]
        while todo:
            c = todo.pop()
            if c in group:
                continue
            group.add(c)
            todo += [x for x in courses[c]["corequisites"] if x in can and x not in student["passed"]]
            todo += [x for x in can if c in courses[x]["corequisites"] and c not in student["passed"]]
        done |= group
        out.append(sorted(group))
    return out


def _unlocks(code, courses):
    return sum(code in c["prerequisites"] for c in courses.values())


def longest_gap(picked):
    """The longest wait between two lectures on the same day, in minutes."""
    days, longest = {}, 0
    for s in picked:
        for m in s["meetings"]:
            days.setdefault(m["day"], []).append((m["start"], m["end"]))
    for ms in days.values():
        ms.sort()
        longest = max([longest] + [b[0] - a[1] for a, b in zip(ms, ms[1:])])
    return longest


def met(picked, wish):
    """Does a finished schedule respect this wish?"""
    if wish["type"] == "include":
        return any(s["course"] == wish["course"] for s in picked)
    if wish["type"] == "few_gaps":
        return longest_gap(picked) <= 60
    return all(fits(s, wish) for s in picked)


def _best_sections(codes, choices, wishes, keep=None):
    """One section per course, no clash, all wishes met, fewest days and gaps.
    keep: a list that collects every timetable seen, to offer other times."""
    lists = []
    for code in codes:
        seen, options = set(), []
        for s in choices[code]:
            if s["seats"] == 0 or not all(fits(s, w) for w in wishes):
                continue
            shape = tuple(sorted((m["day"], m["start"], m["end"]) for m in s["meetings"]))
            if shape not in seen:  # sections at the same time are the same to the solver
                seen.add(shape)
                options.append(s)
        if not options:
            return None
        lists.append(options)
    lists.sort(key=lambda options: (len(options), options[0]["course"]))
    best, steps = [None, None], [0]

    def go(i, picked):
        steps[0] += 1
        if steps[0] > MOST_STEPS and best[0] is not None or steps[0] > MOST_STEPS * 10:
            return
        if i == len(lists):
            if any(w["type"] == "few_gaps" and not met(picked, w) for w in wishes):
                return
            value = _waiting(picked)
            if keep is not None:
                keep.append((value, list(picked)))
            if best[0] is None or value < best[0]:
                best[0], best[1] = value, list(picked)
            return
        for s in lists[i]:
            if not any(clash(s, p) for p in picked):
                go(i + 1, picked + [s])

    go(0, [])
    return best[1]


def _waiting(picked):
    """(days at university, minutes of empty time between lectures)"""
    days = {}
    for s in picked:
        for m in s["meetings"]:
            days.setdefault(m["day"], []).append(m)
    gaps = 0
    for ms in days.values():
        gaps += max(m["end"] for m in ms) - min(m["start"] for m in ms) - sum(m["end"] - m["start"] for m in ms)
    return len(days), gaps


class _Search:
    def __init__(self, student, courses, sections, guide, conditions):
        self.student, self.courses, self.guide = student, courses, guide
        self.items = {i["code"]: i for i in eligibility(student, courses, sections, guide)}
        self.choices, _ = sections_by_course(sections, courses)
        self.conditions = [w for w in conditions if w["type"] != "credits"]
        self.limit = limits(student)
        self.hard_max = 1 if student["probation"] else 2
        can = [i for i in self.items.values() if i["status"] in ("allowed", "conditional")]
        self.must = {w["course"] for w in self.conditions if w["type"] == "include"}
        bundles = _bundles(can, courses, student)
        bundles.sort(key=lambda b: (not self.must & set(b), self.rank(b), b))
        self.bundles = bundles[:MOST_BUNDLES]

    def rank(self, codes):
        """Smaller is better: failed courses first, then ones that open others;
        repeating a passed course only when nothing better fits."""
        items = [self.items[c] for c in codes]
        failed = any(self.student["final"].get(c, {}).get("grade") == "F" for c in codes)
        return (sum(i["repeat"] for i in items), sum(i["status"] == "conditional" for i in items),
                -failed, -sum(_unlocks(c, self.courses) for c in codes),
                sum(self.courses[c]["year"] or 9 for c in codes) / len(codes))

    def sets(self, conditions):
        """Every legal set of courses, by total hours: {hours: [codes, ...]}."""
        skip = {w["course"] for w in conditions if w["type"] == "exclude"}
        must = {w["course"] for w in conditions if w["type"] == "include"}
        usable = [b for b in self.bundles if not skip & set(b)]
        info = []
        for b in usable:
            cs = [self.courses[c] for c in b]
            info.append((b, sum(c["credits"] for c in cs), sum(c["difficulty"] >= HARD for c in cs)))
        out, left, group_of = {}, self.student["group_left"], self.student["group_of"]

        def go(i, picked, hours, hard):
            if picked and must <= {c for b in picked for c in b}:
                out.setdefault(hours, []).append(list(picked))
            for j in range(i, len(info)):
                b, credits, h = info[j]
                if hours + credits > self.limit["top"] or hard + h > self.hard_max:
                    continue
                new = picked + [b]
                used = {}
                for c in (c for x in new for c in x):
                    g = group_of.get(c)
                    if g in left and not self.items[c]["repeat"]:
                        used[g] = used.get(g, 0) + self.courses[c]["credits"]
                # Taking one elective may finish a requirement; a second would be wasted.
                if any(used[g] - left[g] >= self.courses[b[0]]["credits"] and g == group_of.get(b[0]) for g in used):
                    continue
                go(j + 1, new, hours + credits, hard + h)

        go(0, [], 0, 0)
        for hours in out:
            out[hours].sort(key=lambda s: (sum(self.rank(b)[0] for b in s), sum(self.rank(b)[1] for b in s),
                                           sum(self.rank(b)[2] for b in s), sum(self.rank(b)[3] for b in s),
                                           sum(self.rank(b)[4] for b in s), s))
        return out

    def find(self, highest, conditions, preferences, how_many=3):
        """The best schedules at the highest reachable number of hours."""
        sets = self.sets(conditions)
        for hours in sorted((h for h in sets if h <= highest), reverse=True):
            if hours < self.limit["min"]:
                break
            found = []
            for size in range(len(preferences), -1, -1):  # try to meet all wishes, then fewer
                for wanted in combinations(range(len(preferences)), size):
                    wishes = conditions + [preferences[i] for i in wanted]
                    for chosen in sets[hours][:MOST_SETS]:
                        codes = sorted(c for b in chosen for c in b)
                        if any(codes == f["codes"] for f in found):
                            continue
                        need = {preferences[i]["course"] for i in wanted if preferences[i]["type"] == "include"}
                        if not need <= set(codes):
                            continue
                        picked = _best_sections(codes, self.choices, wishes)
                        if picked:
                            found.append({"codes": codes, "picked": picked, "wishes": wishes})
                            if len(found) == how_many:
                                return hours, found
            # Not enough different courses? Offer clearly different times for the
            # same ones: at least two courses must move to another section.
            for f in list(found):
                seen = []
                _best_sections(f["codes"], self.choices, f["wishes"], seen)
                for _, other in sorted(seen, key=lambda x: (x[0], [(s["course"], s["section"]) for s in x[1]])):
                    if len(found) >= how_many:
                        break
                    mine = {(s["course"], s["section"]) for s in other}
                    if all(len(mine - {(s["course"], s["section"]) for s in g["picked"]}) >= min(2, len(mine))
                           for g in found if g["codes"] == f["codes"]):
                        found.append({**f, "picked": other})
            if found:
                return hours, found
        return 0, []

    def most_hours(self, conditions):
        """The most hours possible with these wishes, ignoring the 12-hour minimum."""
        sets = self.sets(conditions)
        for hours in sorted((h for h in sets if h <= self.limit["max"]), reverse=True):
            for chosen in sets[hours][:MOST_SETS]:
                if _best_sections(sorted(c for b in chosen for c in b), self.choices, conditions):
                    return hours
        return 0


def build(student, courses, sections, guide, conditions=(), preferences=(), page=0):
    """Returns {"schedules", "more", "refused", "shortfall", "blocked_by", "limits"}.
    page 0 = the best 3, page 1 = the next 3. "more" says if another page exists."""
    conditions, preferences = list(conditions), list(preferences)
    search = _Search(student, courses, sections, guide, conditions)
    limit = search.limit
    out = {"schedules": [], "refused": [], "shortfall": None, "blocked_by": [], "limits": limit, "more": False}
    asked = next((w["value"] for w in conditions if w["type"] == "credits"), None)
    wished = next((w["value"] for w in preferences if w["type"] == "credits"), None)

    # Requests that would break a rule are refused before anything is built.
    if asked is not None and asked > limit["top"]:
        if asked > 21:
            out["refused"].append(reason(guide, "R4", "ABOVE_21", "R4_TOP", asked=asked, max=21, yours=limit["top"]))
        elif student["probation"]:
            out["refused"].append(reason(guide, "R4", "ABOVE_PROBATION_LIMIT", "R4_PROBATION", asked=asked, max=12))
        else:
            out["refused"].append(reason(guide, "R4", "GPA_TOO_LOW_FOR_OVERLOAD", "R4_APPROVAL",
                                         asked=asked, max=18, gpa=student["gpa"]))
    if asked is not None and asked < limit["min"]:
        out["refused"].append(reason(guide, "R4", "TOO_FEW_HOURS", "R4_MIN", asked=asked, min=limit["min"]))
    for w in conditions:
        if w["type"] == "include":
            item = search.items.get(w["course"])
            if not item or item["status"] not in ("allowed", "conditional"):
                out["refused"].append({"rule": None, "ok": False, "code": "COURSE_NOT_AVAILABLE",
                                       "params": {"course": w["course"], "status": item["status"] if item else "unknown"},
                                       "source": item["reasons"][0]["source"] if item and item["reasons"] else None})
    if out["refused"]:
        return out

    highest = asked if asked is not None else min(wished or 15, limit["max"])
    highest = max(highest, limit["min"])
    wishes = [w for w in preferences if w["type"] != "credits"]
    hours, found = search.find(highest, search.conditions, wishes, (page + 1) * 3 + 1)
    out["more"] = len(found) > (page + 1) * 3

    if not found:  # say which condition is in the way
        for w in search.conditions:
            others = [x for x in search.conditions if x is not w]
            free = _Search(student, courses, sections, guide, others)
            if free.find(highest, others, [], 1)[1]:
                out["blocked_by"].append({"condition": w, "most_hours_with_it": search.most_hours(search.conditions),
                                          "minimum": limit["min"]})
        if not out["blocked_by"]:
            out["shortfall"] = {"asked": highest, "possible": search.most_hours(search.conditions),
                                "minimum": limit["min"], "reason": reason(guide, "R4", "TOO_FEW_HOURS", "R4_MIN")}
        return out

    if asked is not None and hours < asked:
        out["shortfall"] = {"asked": asked, "possible": hours, "minimum": limit["min"],
                            # e.g. 13 and 16 are possible but nothing in between
                            "next_possible": min((h for h in search.sets(search.conditions) if asked < h <= limit["max"]
                                                  and any(_best_sections(sorted(c for b in x for c in b), search.choices, search.conditions)
                                                          for x in search.sets(search.conditions)[h][:MOST_SETS])), default=None),
                            "without_conditions": _Search(student, courses, sections, guide, [])
                            .find(asked, [], [], 1)[0] if search.conditions else hours}

    why = {}
    for f in found[page * 3:(page + 1) * 3]:
        overload = hours > limit["max"]
        broken = check_schedule(f["picked"], student, courses, guide, approved=True)
        if broken or not all(met(f["picked"], w) for w in search.conditions):
            continue  # the last gate: should never happen, and never reaches the student
        prefs = []
        for n, w in enumerate(wishes):
            entry = {"wish": w, "met": met(f["picked"], w)}
            if not entry["met"]:
                if n not in why:
                    why[n] = search.most_hours(search.conditions + [w])
                entry["most_hours_with_it"], entry["minimum"] = why[n], limit["min"]
                entry["in_the_way"] = sorted({s["course"] for s in f["picked"]
                                              if not any(fits(x, w) and x["seats"] != 0
                                                         for x in search.choices[s["course"]])})
            prefs.append(entry)
        out["schedules"].append({
            "credits": hours, "needs_approval": overload, "preferences": prefs,
            "sections": sorted(({"course": s["course"], "name": courses[s["course"]]["name"], "section": s["section"],
                                 "credits": courses[s["course"]]["credits"], "meetings": s["meetings"],
                                 "seats": s["seats"], "room": s["room"], "instructor": s["instructor"],
                                 "other_code": s["other_code"], "conditional": search.items[s["course"]]["status"] == "conditional",
                                 "reasons": search.items[s["course"]]["reasons"], "timetable_row": s["row"]}
                                for s in f["picked"]), key=lambda s: s["course"])})
    return out
