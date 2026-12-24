"""Uses the website's addresses the way a browser does."""
import pytest
from fastapi.testclient import TestClient

from tests.test_files import DATA, REPORT, load


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("RA_DATABASE", str(tmp_path / "test.db"))
    from app import main
    monkeypatch.setenv("ADMIN_PASSWORD", "admin-test-pass")
    monkeypatch.setenv("ADVISOR_PASSWORD", "advisor-test-pass")
    with TestClient(main.app):
        yield main.app


def person(app, username, password=None):
    c = TestClient(app)
    if not username[0].isdigit() and "@" not in username and username not in ("admin", "advisor"):
        username += "@test.com"  # students log in with a number or an email only
    if password:
        r = c.post("/api/auth/login", json={"username": username, "password": password})
    else:
        r = c.post("/api/auth/register", json={"username": username, "name": "سارة محمود", "password": "long-enough"})
    assert r.status_code == 200, r.text
    return c


def with_plan(app, username, file=DATA / "plans/s1001-plan.pdf"):
    c = person(app, username)
    assert c.post("/api/plan/upload", files={"file": ("plan.pdf", load(file))}).status_code == 200
    assert c.post("/api/plan/confirm").status_code == 200
    return c


SARA = {"conditions": [{"type": "credits", "value": 15}, {"type": "no_start_between", "from": "08:00", "to": "08:59"}],
        "preferences": [{"type": "day_off", "day": "THU"}]}


def test_the_whole_journey(app):
    sara = person(app, "2024-0457")
    assert sara.get("/api/courses/eligibility").json()["error"] == "NO_PLAN"
    draft = sara.post("/api/plan/upload", files={"file": ("p.pdf", load(DATA / "plans/s1001-plan.pdf"))}).json()
    assert draft["computed"] == {"gpa": 2.87, "hours": 50} and not draft["confirmed"]
    assert sara.post("/api/schedule/build", json=SARA).json()["error"] == "PLAN_NOT_CONFIRMED"
    assert sara.post("/api/plan/confirm").json()["confirmed"]
    got = sara.post("/api/schedule/build", json=SARA).json()
    assert len(got["schedules"]) == 3
    first = got["schedules"][0]
    assert first["credits"] == 15 and first["sections"][0]["meetings"][0]["start"].count(":") == 1
    assert sara.post(f"/api/schedule/{first['id']}/confirm").json()["status"] == "confirmed"


def test_a_student_cannot_open_anything_of_another(app):
    sara, other = with_plan(app, "sara1"), with_plan(app, "other1")
    mine = sara.post("/api/schedule/build", json=SARA).json()["schedules"][0]["id"]
    for method, end in (("get", ""), ("post", "/confirm"), ("post", "/feedback"), ("post", "/review")):
        r = getattr(other, method)(f"/api/schedule/{mine}{end}", **({"json": {}} if method == "post" else {}))
        assert r.status_code == 404, end
    assert mine not in [s["id"] for s in other.get("/api/schedule").json()["schedules"]]
    assert TestClient(app).get(f"/api/schedule/{mine}").status_code == 401


def test_each_role_has_only_its_own_pages(app):
    student, admin, advisor = person(app, "stud1"), person(app, "admin", "admin-test-pass"), person(app, "advisor", "advisor-test-pass")
    assert student.get("/api/admin/status").status_code == student.get("/api/reviews").status_code == 403
    assert admin.get("/api/reviews").status_code == admin.get("/api/plan").status_code == 403
    assert advisor.get("/api/admin/status").status_code == advisor.get("/api/plan").status_code == 403


def test_wrong_file_changes_nothing(app):
    admin = person(app, "admin", "admin-test-pass")
    before = admin.get("/api/admin/status").json()
    r = admin.post("/api/admin/upload/timetable", files={"file": ("t.csv", load(DATA / "catalog.csv"))})
    assert r.status_code == 400 and r.json()["params"]["looks_like"] == "catalog"
    assert admin.get("/api/admin/status").json() == before
    assert before["catalog"]["count"] == 42 and before["guide"]["count"] == 20


def test_new_files_work_without_code_change(app):
    old = with_plan(app, "olds1")
    admin = person(app, "admin", "admin-test-pass")
    for kind in ("catalog", "timetable"):
        assert admin.post(f"/api/admin/upload/{kind}", files={"file": (kind, load(REPORT / f"{kind}.csv"))}).status_code == 200
    reem = with_plan(app, "reem1", REPORT / "plan-report.pdf")
    got = reem.post("/api/schedule/build", json={"conditions": [{"type": "credits", "value": 15}]}).json()
    assert got["shortfall"]["possible"] == 13
    assert old.get("/api/courses/eligibility").json()["error"] == "PLAN_NEEDS_UPLOAD"


def test_advisor_sees_no_name_and_grades_only_with_permission(app):
    advisor = person(app, "advisor", "advisor-test-pass")
    for username, share in (("2024-0457", False), ("2024-0999", True)):
        c = with_plan(app, username)
        s = c.post("/api/schedule/build", json=SARA).json()["schedules"][0]["id"]
        c.post(f"/api/schedule/{s}/review", json={"message": f"انا ساره رقمي {username} شو رأيك؟", "share_plan": share})
    r = advisor.get("/api/reviews")
    assert "سار" not in r.text and "محمود" not in r.text and "0457" not in r.text and "0999" not in r.text
    private, shared = r.json()["reviews"]
    assert private["plan"] is None and "grade" not in str(private)
    assert shared["plan"]["gpa"] == 2.87
    done = advisor.post(f"/api/reviews/{private['id']}/decision", json={"decision": "approved", "note": "ممتاز"})
    assert done.json()["status"] == "approved"


def test_more_schedules_and_not_for_me(app):
    c = with_plan(app, "more1")
    ask = {"conditions": [{"type": "credits", "value": 14}]}
    first = c.post("/api/schedule/build", json=ask).json()
    key = lambda s: sorted((x["course"], x["section"]) for x in s["sections"])
    assert first["more"]
    second = c.post("/api/schedule/build", json={**ask, "page": 1}).json()
    assert second["schedules"]
    assert not [s for s in second["schedules"] if key(s) in [key(f) for f in first["schedules"]]]
    got = c.post("/api/schedule/build", json=SARA).json()["schedules"][0]
    wishes = c.post(f"/api/schedule/{got['id']}/feedback", json={"reasons": [
        {"type": "swap_course", "value": "1701081136"}, {"type": "too_early"}, {"type": "long_gaps"}]}).json()
    again = c.post("/api/schedule/build", json=wishes).json()
    assert again["schedules"]
    assert all(x["course"] != "1701081136" for s in again["schedules"] for x in s["sections"])


def test_overload_needs_the_advisor(app):
    c = person(app, "over1")
    plan = c.post("/api/plan/upload", files={"file": ("p.png", load(DATA / "plans/s1003-plan.png"))}).json()
    for row in plan["courses"]:  # turn it into a strong student who still has courses left
        if row["grade"] != "F":
            plan = c.post("/api/plan/edit", json={"row": row["row"], "grade": "A"}).json()
    while plan["questions"]:  # our totals now differ from the printed ones
        plan = c.post("/api/plan/answer", json={"question_id": plan["questions"][0]["id"], "value": "keep"}).json()
    assert plan["computed"]["gpa"] >= 3.0
    c.post("/api/plan/confirm")
    s = c.post("/api/schedule/build", json={"conditions": [{"type": "credits", "value": 20}]}).json()["schedules"][0]
    assert s["credits"] == 20 and s["needs_approval"]
    confirm = lambda: c.post(f"/api/schedule/{s['id']}/confirm")
    assert confirm().json()["error"] == "NEEDS_APPROVAL"
    review = c.post(f"/api/schedule/{s['id']}/review", json={"message": ""}).json()["review"]["id"]
    assert confirm().json()["error"] == "NEEDS_APPROVAL"  # asking is not enough
    assert c.post(f"/api/reviews/{review}/decision", json={"decision": "approved"}).status_code == 403
    person(app, "advisor", "advisor-test-pass").post(f"/api/reviews/{review}/decision", json={"decision": "approved"})
    assert confirm().json()["status"] == "confirmed"


def test_new_catalog_marks_confirmed_schedules_outdated(app):
    c = with_plan(app, "keep1")
    s = c.post("/api/schedule/build", json=SARA).json()["schedules"][0]["id"]
    c.post(f"/api/schedule/{s}/confirm")
    admin = person(app, "admin", "admin-test-pass")
    r = admin.post("/api/admin/upload/catalog", files={"file": ("c", load(REPORT / "catalog.csv"))})
    assert r.json()["schedules_outdated"] == 1
    assert c.get(f"/api/schedule/{s}").json()["status"] == "outdated"


def test_delete_my_plan_deletes_everything_made_from_it(app):
    c = with_plan(app, "gone1")
    c.post("/api/schedule/build", json=SARA)
    assert c.delete("/api/plan").json() == {"ok": True}
    assert c.get("/api/plan").status_code == 404
    assert c.get("/api/schedule").json()["schedules"] == []


def test_strange_wishes_never_reach_the_engine(app):
    c = with_plan(app, "odd1")
    for wish in ({"type": "ignore_rules"}, {"type": "credits", "value": "24"}, {"type": "day_off", "day": "x"},
                 {"type": "not_before", "time": "99:00"}, {"type": "include", "course": "1"}):
        assert c.post("/api/schedule/build", json={"conditions": [wish]}).json()["error"] == "BAD_WISH"
    r = c.post("/api/schedule/build", json={"conditions": [{"type": "credits", "value": 24}]}).json()
    assert r["schedules"] == [] and r["refused"][0]["source"]["article"] == 4


def test_not_a_plan(app):
    c = person(app, "junk1")
    assert c.post("/api/plan/upload", files={"file": ("a.txt", b"hello")}).json()["error"] == "NOT_PDF_OR_IMAGE"
    assert c.post("/api/plan/upload", files={"file": ("a.pdf", b"%PDF-1.4 broken")}).json()["error"] == "DAMAGED_FILE"


def test_adding_a_course_that_is_already_there(app):
    c = with_plan(app, "twice1")
    r = c.post("/api/plan/edit", json={"add": {"code": "1910011100", "grade": "A", "term": "2026-1"}})
    assert r.status_code == 400 and r.json()["error"] == "COURSE_ALREADY_IN_PLAN"
    assert c.get("/api/plan").json()["confirmed"] and len(c.get("/api/plan").json()["courses"]) == 20
    r = c.post("/api/plan/edit", json={"add": {"code": "110101241", "grade": "A", "term": "2026-1"}})
    assert len(r.json()["courses"]) == 21


def test_login_with_an_email(app):
    person(app, "Sara@hu.edu.jo")
    person(app, "sara@HU.edu.jo", "long-enough")
    for bad in ("sara@", "@x.com", "a b", "sara", "sara1", "admin"):
        r = TestClient(app).post("/api/auth/register", json={"username": bad, "name": "x", "password": "long-enough"})
        assert r.json()["error"] == "BAD_USERNAME"
    assert TestClient(app).post("/api/auth/login", json={"username": "sara", "password": "x"}).json()["error"] == "BAD_USERNAME"
    person(app, "٢٠٢٤-٠١١١")
    person(app, "2024-0111", "long-enough")
