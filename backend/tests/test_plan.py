from datetime import date, timedelta

from helpers import add_course, add_task, auth_headers, in_days
from planner import PlanTask, build_plan, default_hours

TODAY = date(2026, 12, 1)


def pt(id, days, hours, priority=1.0, **kw):
    return PlanTask(id, f"T{id}", "C", TODAY + timedelta(days=days), hours, priority, **kw)


# ---------- the algorithm ----------

def test_urgent_task_goes_first_and_hours_never_exceed_the_day():
    plan = build_plan([pt(1, 5, 6), pt(2, 1, 3)], TODAY, 4)
    first = plan["days"][0]["blocks"]
    assert first[0]["task_id"] == 2  # earlier deadline first
    assert all(d["total_hours"] <= 4 for d in plan["days"])
    assert plan["late"] == []


def test_priority_breaks_deadline_ties():
    plan = build_plan([pt(1, 2, 4, priority=1), pt(2, 2, 4, priority=9)], TODAY, 4)
    assert plan["days"][0]["blocks"][0]["task_id"] == 2


def test_overload_is_reported_with_missing_hours():
    plan = build_plan([pt(1, 1, 20)], TODAY, 4)  # 2 days x 4h = 8h available for a 20h task
    assert plan["late"][0]["task_id"] == 1
    assert plan["late"][0]["short_hours"] == 12
    assert plan["total_hours_short"] == 12
    assert any("Overloaded" in w for w in plan["warnings"])


def test_overdue_task_is_planned_today_and_flagged():
    plan = build_plan([pt(1, -3, 2)], TODAY, 4)
    assert plan["days"][0]["blocks"][0]["hours"] == 2
    assert plan["late"] == []  # it fits today, so nothing is missing
    big = build_plan([pt(1, -3, 10)], TODAY, 4)
    assert big["late"][0]["overdue"] is True


def test_crunch_week_flagged():
    tasks = [pt(i, 6, 5) for i in range(1, 6)]  # 25h in the first week with 28h capacity -> 89%
    plan = build_plan(tasks, TODAY, 4)
    assert any(w["crunch"] for w in plan["weeks"])
    assert any("Crunch" in w for w in plan["warnings"])


def test_light_load_has_no_warnings():
    plan = build_plan([pt(1, 10, 3)], TODAY, 4)
    assert plan["warnings"] == []


def test_no_tasks_gives_empty_plan():
    plan = build_plan([], TODAY, 4)
    assert plan["late"] == [] and plan["total_hours_needed"] == 0


def test_prerequisite_must_finish_on_an_earlier_day():
    a, b = pt(1, 5, 4), pt(2, 6, 4, prereqs={1})
    plan = build_plan([a, b], TODAY, 8)
    days = {blk["task_id"]: d["date"] for d in plan["days"] for blk in d["blocks"]}
    assert days[1] < days[2]


def test_blocked_task_misses_deadline_when_prerequisite_is_late():
    a, b = pt(1, 3, 16), pt(2, 3, 2, prereqs={1})  # a fills days 0-3; b cannot start before a ends
    plan = build_plan([a, b], TODAY, 4)
    late = {x["task_id"]: x for x in plan["late"]}
    assert 2 in late and late[2]["blocked_by_prerequisite"]


def test_earliest_start_delays_work():
    plan = build_plan([pt(1, 10, 2, earliest_start=TODAY + timedelta(days=4))], TODAY, 4)
    assert plan["days"][-1]["date"] == TODAY + timedelta(days=4)


def test_default_hours_scale_with_difficulty():
    assert default_hours("midsem", 3) == 10
    assert default_hours("midsem", 5) > default_hours("midsem", 1)
    assert default_hours("nonsense", 3) == 2


# ---------- the route ----------

def test_plan_route_uses_daily_hours_and_estimates(client):
    h = auth_headers(client)
    course = add_course(client, h, name="EE301", credits=4, difficulty=3).json()
    add_task(client, h, course["id"], title="Midsem", weightage=30, days=6, task_type="midsem", estimated_hours=12)
    plan = client.get("/plan", headers=h).json()
    assert plan["daily_hours"] == 4
    assert plan["total_hours_needed"] == 12
    assert plan["late"] == []
    assert sum(d["total_hours"] for d in plan["days"]) == 12


def test_plan_route_reports_overload_and_daily_hours_change(client):
    h = auth_headers(client)
    course = add_course(client, h).json()
    add_task(client, h, course["id"], title="Project", weightage=20, days=2, task_type="project", estimated_hours=24)
    assert client.get("/plan", headers=h).json()["late"]
    assert client.patch("/profile", json={"daily_hours": 10}, headers=h).json()["daily_hours"] == 10
    assert client.get("/plan", headers=h).json()["late"] == []


def test_done_tasks_are_not_planned(client):
    h = auth_headers(client)
    course = add_course(client, h).json()
    t = add_task(client, h, course["id"], estimated_hours=5).json()
    client.patch(f"/tasks/{t['id']}", json={"done": True}, headers=h)
    assert client.get("/plan", headers=h).json()["task_count"] == 0


def test_plan_is_private_and_needs_login(client):
    a = auth_headers(client, "a@example.com")
    b = auth_headers(client, "b@example.com")
    add_task(client, a, add_course(client, a).json()["id"], estimated_hours=5)
    assert client.get("/plan", headers=b).json()["task_count"] == 0
    assert client.get("/plan").status_code == 401


def test_plan_rejects_a_wild_today(client):
    h = auth_headers(client)
    assert client.get("/plan?today=2020-01-01", headers=h).status_code == 422
    assert client.get(f"/plan?today={in_days(1)}", headers=h).status_code == 200


def test_estimated_hours_validation_and_clearing(client):
    h = auth_headers(client)
    course = add_course(client, h).json()
    assert add_task(client, h, course["id"], estimated_hours=0).status_code == 422
    t = add_task(client, h, course["id"], estimated_hours=3).json()
    assert t["estimated_hours"] == 3
    assert client.patch(f"/tasks/{t['id']}", json={"estimated_hours": None}, headers=h).json()["estimated_hours"] is None
