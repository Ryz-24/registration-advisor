import json
import re
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app import store
from app.ai import guide_qa
from app.ai.intent import understand
from app.ai.redact import redact
from app.auth import only
from app.db import connect, dump
from app.engine.solver import build, longest_gap
from app.errors import ApiError

router = APIRouter(prefix="/api")
DAYS = {"SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"}


class Build(BaseModel):
    conditions: list[dict] = Field(default=[], max_length=20)
    preferences: list[dict] = Field(default=[], max_length=6)
    page: int = Field(default=0, ge=0, le=9)


class Reason(BaseModel):
    type: Literal["too_early", "too_late", "long_gaps", "day_off", "swap_course"]
    value: str | None = None


class Feedback(BaseModel):
    reasons: list[Reason] = Field(default=[], max_length=5)
    text: str = Field(default="", max_length=1000)


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class Ask(BaseModel):
    message: str = Field(default="", max_length=1000)
    share_plan: bool = False


class Decision(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str = Field(default="", max_length=1000)


def _minutes(text):
    m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(text))
    if not m:
        raise ApiError(400, "BAD_WISH", {"value": str(text)[:40]})
    return int(m[1]) * 60 + int(m[2])


def to_engine(wish):
    """A wish as the website sends it ("08:00") -> as the engine wants it (480).
    Anything unknown is refused: this is the only door into the engine."""
    kind = wish.get("type")
    if kind == "credits" and type(wish.get("value")) is int and 0 < wish["value"] < 100:
        return {"type": kind, "value": wish["value"]}
    if kind == "day_off" and wish.get("day") in DAYS:
        return {"type": kind, "day": wish["day"]}
    if kind == "no_start_between":
        return {"type": kind, "from": _minutes(wish.get("from")), "to": _minutes(wish.get("to"))}
    if kind in ("not_before", "not_after"):
        return {"type": kind, "time": _minutes(wish.get("time"))}
    if kind in ("include", "exclude") and wish.get("course") in store.data()["courses"]:
        return {"type": kind, "course": wish["course"]}
    if kind == "few_gaps":
        return {"type": kind}
    raise ApiError(400, "BAD_WISH", {"value": str(kind)[:40]})


def to_site(wish):
    return {k: store.clock(v) if k in ("from", "to", "time") else v for k, v in wish.items()}


def _show(row, con):
    """One saved schedule, ready for the website."""
    s = json.loads(row["data"])
    sections = [{**x, "name_en": store.name_en(x["course"]),
                 "meetings": [{"day": m["day"], "start": store.clock(m["start"]), "end": store.clock(m["end"])}
                              for m in x["meetings"]]} for x in s["sections"]]
    review = con.execute("SELECT id, message, share_plan, status, note FROM reviews WHERE schedule_id = ?",
                         (row["id"],)).fetchone()
    return {"id": row["id"], "term": row["term"], "status": row["status"], "credits": s["credits"],
            "needs_approval": s["needs_approval"], "sections": sections,
            "preferences": [{**p, "wish": to_site(p["wish"])} for p in s["preferences"]],
            "review": {**dict(review), "share_plan": bool(review["share_plan"])} if review else None}


def _mine(con, schedule_id, user):
    """Another student's schedule answers exactly like one that does not exist."""
    row = con.execute("SELECT * FROM schedules WHERE id = ? AND user_id = ?", (schedule_id, user["id"])).fetchone()
    if not row:
        raise ApiError(404, "NOT_FOUND")
    return row


@router.post("/schedule/understand")
def read_request(body: Text, user=only("student")):
    """Shows what we understood. Nothing is built until the student agrees."""
    student, d = store.student_of(user["id"]), store.data()
    got = understand(redact(body.text, user, d["courses"]), to_engine)
    # Ask the engine itself which wishes break a rule: one place decides.
    refused = build(student, d["courses"], d["sections"], d["guide"], got["conditions"])["refused"]
    if got.pop("rule_request"):
        refused.append({"rule": None, "ok": False, "code": "RULES_CANNOT_CHANGE", "params": {}, "source": None})
    return {**got, "conditions": [to_site(w) for w in got["conditions"]],
            "preferences": [to_site(w) for w in got["preferences"]], "refused": refused}


@router.post("/ask")
def ask_guide(body: Text, user=only("student")):
    return guide_qa.answer(redact(body.text, user, store.data()["courses"]))


@router.post("/schedule/build")
def build_schedules(body: Build, user=only("student")):
    student, d = store.student_of(user["id"]), store.data()
    conditions, preferences = [to_engine(w) for w in body.conditions], [to_engine(w) for w in body.preferences]
    result = build(student, d["courses"], d["sections"], d["guide"], conditions, preferences, body.page)
    wishes = {"conditions": conditions, "preferences": preferences}
    with connect() as con:
        # Old suggestions nobody chose are cleaned up when a new search starts.
        if body.page == 0:
            con.execute("DELETE FROM schedules WHERE user_id = ? AND status IN ('suggested', 'outdated') "
                        "AND id NOT IN (SELECT schedule_id FROM reviews)", (user["id"],))
        shown = []
        for s in result["schedules"]:
            new = con.execute("INSERT INTO schedules (user_id, term, status, data, created) VALUES (?,?,'suggested',?,?)",
                              (user["id"], d["term"], dump({**s, "wishes": wishes}), store.now())).lastrowid
            shown.append(_show(con.execute("SELECT * FROM schedules WHERE id = ?", (new,)).fetchone(), con))
    blocked = [{**b, "condition": to_site(b["condition"])} for b in result["blocked_by"]]
    return {**result, "schedules": shown, "blocked_by": blocked, "page": body.page, "more": result["more"] and body.page < 9}


@router.get("/schedule")
def my_schedules(user=only("student")):
    with connect() as con:
        rows = con.execute("SELECT * FROM schedules WHERE user_id = ? ORDER BY id", (user["id"],)).fetchall()
        return {"schedules": [_show(r, con) for r in rows]}


@router.get("/schedule/{schedule_id}")
def one_schedule(schedule_id: int, user=only("student")):
    with connect() as con:
        return _show(_mine(con, schedule_id, user), con)


@router.post("/schedule/{schedule_id}/confirm")
def confirm(schedule_id: int, user=only("student")):
    """The student fixes the schedule here. It does not register at the university."""
    student = store.student_of(user["id"])
    with connect() as con:
        row = _mine(con, schedule_id, user)
        review = con.execute("SELECT status FROM reviews WHERE schedule_id = ?", (schedule_id,)).fetchone()
        approved = bool(review) and review["status"] == "approved"
        broken = store.problems(json.loads(row["data"]), student, approved)
        if [b for b in broken if b["code"] == "NEEDS_APPROVAL"]:
            raise ApiError(409, "NEEDS_APPROVAL", {"hours": json.loads(row["data"])["credits"]})
        if broken:
            raise ApiError(409, "BREAKS_RULES", {"reasons": broken})
        con.execute("UPDATE schedules SET status = 'suggested' WHERE user_id = ? AND term = ? AND status = 'confirmed'",
                    (user["id"], row["term"]))
        con.execute("UPDATE schedules SET status = 'confirmed' WHERE id = ?", (schedule_id,))
        return _show(_mine(con, schedule_id, user), con)


@router.post("/schedule/{schedule_id}/feedback")
def not_for_me(schedule_id: int, body: Feedback, user=only("student")):
    """Turns "I don't like it because..." into wishes. Returns the full new list,
    which the website shows as chips and sends to /schedule/build."""
    with connect() as con:
        row = _mine(con, schedule_id, user)
        s = json.loads(row["data"])
        con.execute("INSERT INTO feedback (schedule_id, reasons, created) VALUES (?,?,?)",
                    (schedule_id, dump({"reasons": [r.model_dump() for r in body.reasons], "text": redact(body.text, user)}), store.now()))
    times = [m for x in s["sections"] for m in x["meetings"]]
    conditions, preferences = s["wishes"]["conditions"], s["wishes"]["preferences"]

    def add(target, wish, same=("type",)):
        target[:] = [w for w in target if any(w.get(k) != wish.get(k) for k in same)] + [wish]

    for r in body.reasons:
        if r.type == "too_early" and times:
            add(preferences, {"type": "not_before", "time": min(m["start"] for m in times) + 60})
        elif r.type == "too_late" and times:
            add(preferences, {"type": "not_after", "time": max(m["end"] for m in times) - 60})
        elif r.type == "long_gaps" and longest_gap(s["sections"]) > 0:
            add(preferences, {"type": "few_gaps"})
        elif r.type == "day_off":
            add(preferences, to_engine({"type": "day_off", "day": r.value}), ("type", "day"))
        elif r.type == "swap_course":
            add(conditions, to_engine({"type": "exclude", "course": r.value}), ("type", "course"))
    unknown, used_ai = [], False
    if body.text.strip():
        got = understand(redact(body.text, user, store.data()["courses"]), to_engine, complaint=True,
                         about=[x["course"] for x in s["sections"]])
        unknown, used_ai = got["not_understood"], got["used_ai"]
        for target, new in ((conditions, got["conditions"]), (preferences, got["preferences"])):
            for w in new:
                w.pop("words")
                if w["type"] == "credits":  # one number of hours, wherever it was before
                    conditions[:] = [x for x in conditions if x["type"] != "credits"]
                add(target, w, tuple(w) if w["type"] in ("day_off", "include", "exclude") else ("type",))
    return {"conditions": [to_site(w) for w in conditions], "preferences": [to_site(w) for w in preferences[:6]],
            "not_understood": unknown, "used_ai": used_ai}


@router.post("/schedule/{schedule_id}/review")
def ask_advisor(schedule_id: int, body: Ask, user=only("student")):
    store.student_of(user["id"])
    with connect() as con:
        row = _mine(con, schedule_id, user)
        if row["status"] == "outdated":
            raise ApiError(409, "SCHEDULE_OUTDATED")
        if con.execute("SELECT 1 FROM reviews WHERE schedule_id = ?", (schedule_id,)).fetchone():
            raise ApiError(409, "ALREADY_SENT")
        con.execute("INSERT INTO reviews (schedule_id, message, share_plan, status, created) VALUES (?,?,?,'pending',?)",
                    (schedule_id, redact(body.message, user), body.share_plan, store.now()))
        return _show(_mine(con, schedule_id, user), con)


def _for_advisor(row, con):
    """No name, no number: only the alias. Grades only if the student agreed."""
    schedule = con.execute("SELECT * FROM schedules WHERE id = ?", (row["schedule_id"],)).fetchone()
    alias = con.execute("SELECT alias FROM users WHERE id = ?", (schedule["user_id"],)).fetchone()["alias"]
    shown, plan = _show(schedule, con), None
    shown.pop("review")
    if row["share_plan"]:
        saved = con.execute("SELECT data FROM plans WHERE user_id = ?", (schedule["user_id"],)).fetchone()
        if saved:
            p = json.loads(saved["data"])
            plan = {**p["computed"], "courses": [
                {"code": c["code"], "name": c["name"], "name_en": store.name_en(c["code"]), "credits": c["credits"],
                 "grade": c["grade"], "status": c["status"], "term": c["term"]}
                for c in p["courses"] if c["status"] != "not_taken" and not c["duplicate_of"]]}
    else:  # the reasons mention grades of earlier courses
        for x in shown["sections"]:
            x.pop("reasons")
    return {"id": row["id"], "alias": alias, "message": row["message"], "status": row["status"], "note": row["note"],
            "created": row["created"], "schedule": shown, "plan": plan}


@router.get("/reviews")
def inbox(user=only("advisor")):
    with connect() as con:
        rows = con.execute("SELECT * FROM reviews ORDER BY status != 'pending', id").fetchall()
        return {"reviews": [_for_advisor(r, con) for r in rows]}


@router.post("/reviews/{review_id}/decision")
def decide(review_id: int, body: Decision, user=only("advisor")):
    with connect() as con:
        if not con.execute("UPDATE reviews SET status = ?, note = ? WHERE id = ?",
                           (body.decision, body.note, review_id)).rowcount:
            raise ApiError(404, "NOT_FOUND")
        return _for_advisor(con.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone(), con)
