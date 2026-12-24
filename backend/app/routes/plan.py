import json

from fastapi import APIRouter, UploadFile
from pydantic import BaseModel

from app import store
from app.auth import only
from app.db import connect, dump
from app.engine.eligibility import eligibility
from app.engine.student import limits
from app.errors import ApiError
from app.ingest.plan_parser import BadAnswer, answer, best_plan, edit
from app.ingest.plan_reader import PlanUnreadable, read_plan_ways
from app.routes.admin import read_upload

router = APIRouter(prefix="/api")


class Answer(BaseModel):
    question_id: str
    value: str


class Edit(BaseModel):
    row: int | None = None
    code: str | None = None
    grade: str | None = None
    remove: bool = False
    add: dict | None = None


def _show(plan, confirmed):
    shown = {k: v for k, v in plan.items() if k not in ("raw", "settled")}
    shown["courses"] = [{**c, "name_en": store.name_en(c["code"])} for c in plan["courses"]]
    return {**shown, "confirmed": bool(confirmed)}


def _load(user):
    with connect() as con:
        row = con.execute("SELECT * FROM plans WHERE user_id = ?", (user["id"],)).fetchone()
    if not row:
        raise ApiError(404, "NO_PLAN")
    return json.loads(row["data"]), row["confirmed"]


def _save(user, plan, confirmed=0):
    with connect() as con:
        con.execute("INSERT INTO plans VALUES (?,?,?) ON CONFLICT(user_id) DO UPDATE SET confirmed = excluded.confirmed, "
                    "data = excluded.data", (user["id"], confirmed, dump(plan)))
        if not confirmed:  # suggestions made from the old plan are no longer true
            con.execute("UPDATE schedules SET status = 'outdated' WHERE user_id = ? AND status != 'outdated'", (user["id"],))
    return _show(plan, confirmed)


@router.post("/plan/upload")
def upload(file: UploadFile, user=only("student")):
    """The file is read here and then forgotten: only courses and grades are kept."""
    try:
        plan = best_plan(read_plan_ways(read_upload(file)), store.data()["courses"])
    except PlanUnreadable as e:
        raise ApiError(400, str(e)) from e
    return _save(user, plan)


@router.get("/plan")
def get(user=only("student")):
    return _show(*_load(user))


@router.post("/plan/answer")
def give_answer(body: Answer, user=only("student")):
    plan, _ = _load(user)
    try:
        return _save(user, answer(plan, body.question_id, body.value, store.data()["courses"]))
    except BadAnswer as e:
        raise ApiError(400, str(e)) from e


@router.post("/plan/edit")
def change(body: Edit, user=only("student")):
    plan, _ = _load(user)
    try:
        return _save(user, edit(plan, body.model_dump(exclude_none=True), store.data()["courses"]))
    except BadAnswer as e:
        raise ApiError(400, str(e)) from e


@router.post("/plan/confirm")
def confirm(user=only("student")):
    plan, _ = _load(user)
    if plan["questions"]:
        raise ApiError(409, "QUESTIONS_OPEN", {"count": len(plan["questions"])})
    return _save(user, plan, confirmed=1)


@router.delete("/plan")
def delete(user=only("student")):
    """Article 20: the plan goes, and so does everything made from it."""
    with connect() as con:
        con.execute("DELETE FROM schedules WHERE user_id = ?", (user["id"],))
        con.execute("DELETE FROM plans WHERE user_id = ?", (user["id"],))
    return {"ok": True}


@router.get("/courses/eligibility")
def courses(user=only("student")):
    d, student = store.data(), store.student_of(user["id"])
    items = eligibility(student, d["courses"], d["sections"], d["guide"])
    return {"gpa": student["gpa"], "hours": student["hours"], "probation": student["probation"],
            "limits": limits(student), "courses": [{**i, "name_en": store.name_en(i["code"])} for i in items]}
