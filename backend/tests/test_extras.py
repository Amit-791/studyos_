from datetime import date, timedelta

import ics
import mailer
from database import SessionLocal
from helpers import add_course, add_task, auth_headers, in_days
from models import User


def verify(email):
    with SessionLocal() as db:
        db.query(User).filter(User.email == email).one().email_verified = True
        db.commit()


# ---------- calendar ----------

def test_ics_escaping_and_folding():
    BS = chr(92)
    assert ics._escape("a;b,c" + BS + "d" + chr(10) + "e") == f"a{BS};b{BS},c{BS}{BS}d{BS}ne"
    long_line = "SUMMARY:" + "é" * 80
    folded = ics._fold(long_line)
    assert all(len(p.encode("utf-8")) <= 75 for p in folded)
    assert all(p.startswith(" ") for p in folded[1:])
    assert "".join([folded[0]] + [p[1:] for p in folded[1:]]) == long_line  # nothing lost


def test_ics_file_shape():
    text = ics.calendar([ics.all_day_event("x@studyos", date(2026, 12, 5), "Quiz; one")])
    assert text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n")
    assert "DTSTART;VALUE=DATE:20261205" in text and "DTEND;VALUE=DATE:20261206" in text
    assert "SUMMARY:Quiz" + chr(92) + "; one" in text


def test_calendar_route_lists_open_tasks_only(client):
    h = auth_headers(client)
    course = add_course(client, h, name="EE301").json()
    open_task = add_task(client, h, course["id"], title="Midsem", weightage=30, days=7).json()
    done = add_task(client, h, course["id"], title="Old quiz").json()
    client.patch(f"/tasks/{done['id']}", json={"done": True}, headers=h)
    res = client.get("/calendar/export.ics", headers=h)
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/calendar")
    assert "attachment" in res.headers["content-disposition"]
    assert res.text.count("BEGIN:VEVENT") == 1
    assert "EE301: Midsem (due)" in res.text and f"UID:task-{open_task['id']}@studyos" in res.text
    assert client.get("/calendar/export.ics").status_code == 401


def test_calendar_with_plan_adds_study_blocks(client):
    h = auth_headers(client)
    add_task(client, h, add_course(client, h).json()["id"], days=5, estimated_hours=6)
    text = client.get("/calendar/export.ics?include_plan=true", headers=h).text
    assert text.count("BEGIN:VEVENT") > 1 and "Study " in text


# ---------- study log ----------

def test_log_and_list_and_delete(client):
    h = auth_headers(client)
    course = add_course(client, h).json()
    res = client.post("/study-log", json={"course_id": course["id"], "minutes": 90, "note": "Chapter 3"}, headers=h)
    assert res.status_code == 201 and res.json()["day"] == date.today().isoformat()
    assert [e["minutes"] for e in client.get("/study-log", headers=h).json()] == [90]
    assert client.delete(f"/study-log/{res.json()['id']}", headers=h).status_code == 204
    assert client.get("/study-log", headers=h).json() == []


def test_log_validation(client):
    h = auth_headers(client)
    course = add_course(client, h).json()
    post = lambda **kw: client.post("/study-log", json={"course_id": course["id"], **kw}, headers=h).status_code
    assert post(minutes=2) == 422
    assert post(minutes=900) == 422
    assert post(minutes=30, day=in_days(1)) == 422  # future
    assert post(minutes=30, day=in_days(-400)) == 422  # too old
    other = add_course(client, h, name="Other").json()
    task = add_task(client, h, other["id"]).json()
    assert post(minutes=30, task_id=task["id"]) == 422  # task from another course
    assert post(minutes=30, task_id=None) == 201


def test_log_is_private(client):
    a = auth_headers(client, "a@example.com")
    b = auth_headers(client, "b@example.com")
    course = add_course(client, a).json()
    entry = client.post("/study-log", json={"course_id": course["id"], "minutes": 30}, headers=a).json()
    assert client.get("/study-log", headers=b).json() == []
    assert client.delete(f"/study-log/{entry['id']}", headers=b).status_code == 404
    assert client.post("/study-log", json={"course_id": course["id"], "minutes": 30}, headers=b).status_code == 404


def test_weekly_summary_and_streak(client):
    h = auth_headers(client)
    course = add_course(client, h, hours_per_week=4).json()
    for n in (0, -1, -2):
        client.post("/study-log", json={"course_id": course["id"], "minutes": 60, "day": in_days(n)}, headers=h)
    s = client.get("/study-log/summary", headers=h).json()
    assert s["streak_days"] == 3
    row = s["courses"][0]
    assert row["target_minutes"] == 240
    assert row["minutes"] <= 180 and row["percent_of_target"] == round(100 * row["minutes"] / 240)
    assert len(s["days"]) == 7


def test_streak_survives_an_empty_today(client):
    h = auth_headers(client)
    course = add_course(client, h).json()
    for n in (-1, -2):
        client.post("/study-log", json={"course_id": course["id"], "minutes": 30, "day": in_days(n)}, headers=h)
    assert client.get("/study-log/summary", headers=h).json()["streak_days"] == 2
    client.post("/study-log", json={"course_id": course["id"], "minutes": 30, "day": in_days(-5)}, headers=h)
    assert client.get("/study-log/summary", headers=h).json()["streak_days"] == 2  # a gap ends the streak


# ---------- shared tasks ----------

def share(client, h, task):
    return client.post("/shared", json={"task_id": task["id"]}, headers=h)


def test_sharing_needs_a_verified_email(client):
    h = auth_headers(client, "a@example.com")
    task = add_task(client, h, add_course(client, h).json()["id"]).json()
    assert share(client, h, task).status_code == 403
    verify("a@example.com")
    assert share(client, h, task).status_code == 201


def test_classmate_adds_shared_task_to_own_course(client):
    a = auth_headers(client, "a@example.com")
    b = auth_headers(client, "b@example.com")
    verify("a@example.com")
    ta = add_task(client, a, add_course(client, a, name="EE301").json()["id"], title="Assignment 2", weightage=8, days=4).json()
    code = share(client, a, ta).json()["code"]
    assert len(code) == 8

    preview = client.get(f"/shared/{code.lower()}", headers=b).json()  # codes are case-insensitive
    assert preview["title"] == "Assignment 2" and preview["course_name"] == "EE301" and preview["weightage"] == 8

    cb = add_course(client, b, name="Signals").json()
    added = client.post(f"/shared/{code}/add", json={"course_id": cb["id"]}, headers=b)
    assert added.status_code == 201
    mine = client.get("/tasks", headers=b).json()
    assert [(t["title"], t["weightage"], t["course_name"], t["deadline"]) for t in mine] == [
        ("Assignment 2", 8, "Signals", ta["deadline"])
    ]
    assert client.post(f"/shared/{code}/add", json={"course_id": cb["id"]}, headers=b).status_code == 409


def test_cannot_add_shared_task_to_someone_elses_course(client):
    a = auth_headers(client, "a@example.com")
    b = auth_headers(client, "b@example.com")
    verify("a@example.com")
    course_a = add_course(client, a).json()
    code = share(client, a, add_task(client, a, course_a["id"]).json()).json()["code"]
    assert client.post(f"/shared/{code}/add", json={"course_id": course_a["id"]}, headers=b).status_code == 404


def test_unknown_code_and_login_needed(client):
    b = auth_headers(client, "b@example.com")
    assert client.get("/shared/ZZZZZZZZ", headers=b).status_code == 404
    assert client.get("/shared/ZZZZZZZZ").status_code == 401


def test_stop_sharing(client):
    a = auth_headers(client, "a@example.com")
    b = auth_headers(client, "b@example.com")
    verify("a@example.com")
    code = share(client, a, add_task(client, a, add_course(client, a).json()["id"]).json()).json()["code"]
    assert len(client.get("/shared/mine", headers=a).json()) == 1
    assert client.delete(f"/shared/{code}", headers=b).status_code == 404  # not yours
    assert client.delete(f"/shared/{code}", headers=a).status_code == 204
    assert client.get(f"/shared/{code}", headers=b).status_code == 404


def test_code_guessing_is_rate_limited(client):
    b = auth_headers(client, "b@example.com")
    codes = [client.get("/shared/AAAAAAAA", headers=b).status_code for _ in range(61)]
    assert codes[0] == 404 and codes[-1] == 429
