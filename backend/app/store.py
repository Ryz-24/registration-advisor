"""The active catalog, timetable and guide, kept ready in memory."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from app.db import connect
from app.engine.eligibility import sections_by_course
from app.engine.rules import check_schedule
from app.engine.student import make_student
from app.errors import ApiError
from app.ingest.guide import QUOTES, read_guide, source
from app.ingest.tables import FileRejected, read_catalog, read_timetable

FILES = Path(__file__).resolve().parents[2] / "data"
FIRST = {"catalog": FILES / "catalog.csv", "timetable": FILES / "timetable_2026-2.csv",
         "guide": FILES / "guide" / "registration-guide.md"}
NAMES_EN = json.loads((Path(__file__).parent / "course_names_en.json").read_text(encoding="utf-8"))
_ready = {}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse(files):
    """Checks all three together. Raises FileRejected if one cannot be used."""
    catalog = read_catalog(files["catalog"])
    timetable = read_timetable(files["timetable"], catalog["courses"])
    try:
        guide = read_guide(files["guide"])
    except UnicodeDecodeError:
        guide = {}
    if not guide:
        raise FileRejected("NOT_A_GUIDE")
    missing = sorted({key.split("_")[0] for key in QUOTES if source(guide, key) is None})
    return {"courses": catalog["courses"], "sections": timetable["sections"], "term": timetable["term"],
            "guide": guide, "guide_text": files["guide"].decode("utf-8-sig"),
            "warnings": {"catalog": catalog["warnings"], "timetable": timetable["warnings"],
                         "guide": [{"row": 0, "warning": "RULE_WITHOUT_QUOTE", "value": m} for m in missing]}}


def _saved():
    with connect() as con:
        return {r["kind"]: r["content"] for r in con.execute("SELECT kind, content FROM datasets")}


def start():
    """First run: load the organisers' files, so the site works at once."""
    have = _saved()
    with connect() as con:
        for kind, file in FIRST.items():
            if kind not in have:
                con.execute("INSERT INTO datasets VALUES (?,?,?,?)", (kind, file.name, file.read_bytes(), now()))
    _ready.clear()
    _ready.update(_parse(_saved()))


def data():
    return _ready


def replace(kind, filename, content):
    """Check first, change after. A rejected file changes nothing."""
    fresh = _parse({**_saved(), kind: content})
    with connect() as con:
        con.execute("UPDATE datasets SET filename = ?, content = ?, uploaded = ? WHERE kind = ?",
                    (filename, content, now(), kind))
    _ready.clear()
    _ready.update(fresh)
    return fresh["warnings"][kind], _mark_outdated()


def _mark_outdated():
    """Confirmed schedules that no longer work with the new files."""
    changed = 0
    with connect() as con:
        for row in con.execute("SELECT * FROM schedules WHERE status = 'confirmed'").fetchall():
            try:
                broken = problems(json.loads(row["data"]), student_of(row["user_id"], con), approved=True)
            except ApiError:  # the plan itself no longer fits the new catalog
                broken = True
            if broken:
                con.execute("UPDATE schedules SET status = 'outdated' WHERE id = ?", (row["id"],))
                changed += 1
    return changed


def student_of(user_id, con=None):
    """The rules' view of a student. Refuses while the plan is not confirmed."""
    if con is None:
        with connect() as con:
            return student_of(user_id, con)
    row = con.execute("SELECT * FROM plans WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        raise ApiError(409, "NO_PLAN")
    if not row["confirmed"]:
        raise ApiError(409, "PLAN_NOT_CONFIRMED")
    plan = json.loads(row["data"])
    lost = [c["code"] for c in plan["courses"] if c["name"] and c["code"] not in data()["courses"]]
    if lost:  # the admin changed to another catalog
        raise ApiError(409, "PLAN_NEEDS_UPLOAD", {"courses": lost[:5]})
    return make_student(plan["courses"], plan["groups"])


def problems(schedule, student, approved):
    """All nine rules again, on today's timetable, for a saved schedule."""
    d = data()
    offered, _ = sections_by_course(d["sections"], d["courses"])
    picked = []
    for s in schedule["sections"]:
        same = next((x for x in offered.get(s["course"], []) if x["section"] == s["section"]), None)
        if same is None or same["meetings"] != s["meetings"]:
            same = {**s, "offered": False}  # gone, or its time moved
        picked.append(same)
    return check_schedule(picked, student, d["courses"], d["guide"], approved=approved)


def name_en(code):
    return NAMES_EN.get(code) if re.fullmatch(r"\d+", code) else None


def clock(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"
