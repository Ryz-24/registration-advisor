"""Checks the nine rules, "What can I take?" and the schedule builder."""
import pytest

from app.engine.eligibility import eligibility, sections_by_course
from app.engine.rules import check_schedule
from app.engine.solver import build
from app.engine.student import limits, make_student
from app.ingest.guide import QUOTES, read_guide, source
from app.ingest.plan_parser import parse_plan
from app.ingest.plan_reader import read_plan
from app.ingest.tables import read_catalog, read_timetable
from tests.test_files import DATA, REPORT, load

GUIDE_TEXT = (DATA / "guide/registration-guide.md").read_text(encoding="utf-8")
GUIDE = read_guide(GUIDE_TEXT.encode())
NOT_AT_8 = {"type": "no_start_between", "from": 480, "to": 539}
NO_THURSDAY = {"type": "day_off", "day": "THU"}


def hours(n):
    return {"type": "credits", "value": n}


def world(folder, timetable, plan=None):
    courses = read_catalog(load(folder / "catalog.csv"))["courses"]
    sections = read_timetable(load(folder / timetable), courses)["sections"]
    got = parse_plan(read_plan(load(folder / plan)), courses) if plan else {"courses": [], "groups": []}
    return make_student(got["courses"], got["groups"]), courses, sections, GUIDE


@pytest.fixture(scope="module")
def sara():
    return world(DATA, "timetable_2026-2.csv", "plans/s1001-plan.pdf")


@pytest.fixture(scope="module")
def laith():
    return world(DATA, "timetable_2026-2.csv", "plans/s1002-plan.pdf")


@pytest.fixture(scope="module")
def joud():
    return world(DATA, "timetable_2026-2.csv", "plans/s1003-plan.png")


@pytest.fixture(scope="module")
def reem():
    return world(REPORT, "timetable.csv", "plan-report.pdf")


def recheck(result, who):
    """Take each finished schedule and test it again from the timetable itself."""
    student, courses, sections, guide = who
    offered, _ = sections_by_course(sections, courses)
    for schedule in result["schedules"]:
        picked = [next(x for x in offered[s["course"]] if x["section"] == s["section"]) for s in schedule["sections"]]
        assert check_schedule(picked, student, courses, guide, approved=schedule["needs_approval"]) == []
        assert schedule["credits"] == sum(courses[s["course"]]["credits"] for s in schedule["sections"])


def test_every_quote_is_in_the_guide_word_for_word():
    assert len(GUIDE) == 20
    for key in QUOTES:
        assert source(GUIDE, key)["quote"] in GUIDE_TEXT


def test_sara_from_the_brief(sara):
    result = build(*sara, [hours(15), NOT_AT_8], [NO_THURSDAY])
    assert len(result["schedules"]) == 3
    recheck(result, sara)
    for schedule in result["schedules"]:
        assert schedule["credits"] == 15
        assert all(not 480 <= m["start"] <= 539 for s in schedule["sections"] for m in s["meetings"])
        thursday = schedule["preferences"][0]
        assert not thursday["met"] and thursday["most_hours_with_it"] == 10


def test_same_request_gives_same_answer(sara):
    ask = ([hours(15), NOT_AT_8], [NO_THURSDAY])
    assert build(*sara, *ask) == build(*sara, *ask)


def test_what_can_sara_take(sara):
    items = eligibility(*sara)
    count = lambda s: sum(i["status"] == s for i in items)
    assert (count("allowed"), count("blocked"), count("not_offered"), count("passed")) == (8, 5, 11, 18)
    assert all(i["reasons"] and all(r["source"] for r in i["reasons"]) for i in items)
    physics2 = next(i for i in items if i["code"] == "110102102")
    assert physics2["reasons"][0]["params"]["grade"] == "W"


def test_report_student_gets_13_not_15(reem):
    result = build(*reem, [hours(15)])
    recheck(result, reem)
    assert result["shortfall"]["possible"] == 13
    codes = {s["course"]: s for s in result["schedules"][0]["sections"]}
    project = codes["7704041121"]
    assert project["other_code"] == "7708880499" and project["credits"] == 1 and project["conditional"]
    status = {i["code"]: i["status"] for i in eligibility(*reem)}
    assert status["7702021205"] == status["7702021209"] == "requirement_complete"  # electives are finished
    assert status["7705051206"] == "blocked"                                        # the only section is full


def test_course_of_another_department_is_mentioned_but_never_offered(sara):
    project = next(i for i in eligibility(*sara) if i["code"] == "1910011490")
    assert project["status"] == "not_offered"
    assert any(r["code"] == "SAME_NAME_OTHER_DEPARTMENT" for r in project["reasons"])


def test_probation(joud):
    assert limits(joud[0])["top"] == 12
    assert build(*joud, [hours(15)])["refused"][0]["code"] == "ABOVE_PROBATION_LIMIT"
    result = build(*joud)
    assert result["schedules"]
    recheck(result, joud)


def test_too_many_hours_is_refused(sara, laith):
    assert build(*sara, [hours(24)])["refused"][0]["code"] == "ABOVE_21"
    assert build(*sara, [hours(20)])["refused"][0]["code"] == "GPA_TOO_LOW_FOR_OVERLOAD"
    assert build(*laith, [hours(20)])["refused"] == []  # GPA 3.45: may ask the advisor
    assert build(*sara, [hours(6)])["refused"][0]["code"] == "TOO_FEW_HOURS"


def test_impossible_condition_is_named_not_relaxed(sara):
    result = build(*sara, [hours(15), NO_THURSDAY])
    assert result["schedules"] == []
    assert result["blocked_by"][0]["condition"] == NO_THURSDAY


def test_new_student_with_no_courses():
    who = world(DATA, "timetable_2026-2.csv")
    result = build(*who, [hours(15)])
    recheck(result, who)
    assert {s["credits"] for s in result["schedules"]} <= {12, 13, 14, 15}


def section(code, number="1", day="SUN", start=600, end=660, seats=None):
    return {"course": code, "section": number, "seats": seats, "meetings": [{"day": day, "start": start, "end": end}]}


def broken(who, *picked, **more):
    return {r["rule"] + ":" + r["code"] for r in check_schedule(list(picked), who[0], who[1], GUIDE, **more)}


def test_a_bad_schedule_names_every_broken_rule(sara):
    found = broken(sara,
                   section("110102102"),                               # R1 Physics 2 without Physics 1
                   section("1910011212", start=659, end=720),          # R2 no lab, R3 one shared minute
                   section("110101241", day="MON", seats=0),           # R5 full
                   {**section("1910011320", day="TUE"), "offered": False},  # R6
                   section("1910011250", day="WED"),                   # R7 already passed (C+)
                   section("110101241", "2", day="THU"),               # R8 second section
                   section("1910011460", day="THU", start=800, end=860))    # R7, and R9: a third hard course
    assert {f.split(":")[0] for f in found} >= {"R1", "R2", "R3", "R5", "R6", "R7", "R8", "R9"}
    assert "R4:TOO_FEW_HOURS" in broken(sara, section("110101241"))


def test_lectures_that_only_touch_do_not_clash(sara):
    a, b = section("110101241", end=660), section("1701081136", start=660, end=720)
    assert "R3:TIME_CLASH" not in broken(sara, a, b)
    assert "R3:TIME_CLASH" in broken(sara, a, section("1701081136", start=659, end=720))
