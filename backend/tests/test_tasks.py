from datetime import date, timedelta

from helpers import add_course, add_task, auth_headers, in_days
from priority import explain, priority_score

TODAY = date(2026, 11, 29)


# ---------- the priority formula on its own ----------

def test_priority_is_weightage_times_credits_per_day_left():
    assert priority_score(30, 4, TODAY + timedelta(days=3), TODAY) == 40.0
    assert priority_score(5, 2, TODAY + timedelta(days=1), TODAY) == 10.0
    assert priority_score(40, 3, TODAY + timedelta(days=30), TODAY) == 4.0


def test_more_credits_means_higher_priority():
    deadline = TODAY + timedelta(days=5)
    assert priority_score(20, 4, deadline, TODAY) > priority_score(20, 2, deadline, TODAY)


def test_due_today_or_overdue_counts_as_one_day_left():
    assert priority_score(30, 2, TODAY, TODAY) == 60.0
    assert priority_score(30, 2, TODAY - timedelta(days=10), TODAY) == 60.0


def test_zero_weightage_gives_zero_priority():
    assert priority_score(0, 4, TODAY + timedelta(days=3), TODAY) == 0.0


def test_explanation_text():
    assert explain(30, 4, TODAY + timedelta(days=3), TODAY) == "30% of grade x 4 credits, 3 days left"
    assert explain(5, 2.5, TODAY + timedelta(days=1), TODAY) == "5% of grade x 2.5 credits, 1 day left"
    assert explain(30, 4, TODAY - timedelta(days=2), TODAY) == "30% of grade x 4 credits, due today or overdue"


def test_risk_factor_scales_the_priority():
    deadline = TODAY + timedelta(days=2)
    assert priority_score(40, 4, deadline, TODAY, factor=1.5) == 120.0
    assert priority_score(40, 4, deadline, TODAY, factor=0.25) == 20.0


def test_explanation_mentions_the_target_note():
    text = explain(40, 4, TODAY + timedelta(days=2), TODAY, note="needs 60% on the rest", factor=1.1)
    assert text == "40% of grade x 4 credits, 2 days left, needs 60% on the rest (x1.1)"


# ---------- the routes ----------

def test_tasks_need_login(client):
    assert client.get("/tasks").status_code == 401
    body = {"title": "x", "course_id": 1, "weightage": 1, "deadline": in_days(1)}
    assert client.post("/tasks", json=body).status_code == 401


def test_create_task_returns_priority_and_reason(client):
    headers = auth_headers(client)
    course = add_course(client, headers, "EE301", 4).json()
    response = add_task(client, headers, course["id"], title="Endsem", weightage=40, days=2, task_type="endsem")
    assert response.status_code == 201
    body = response.json()
    assert body["priority"] == 80.0  # 40 x 4 / 2
    assert body["why"] == "40% of grade x 4 credits, 2 days left"
    assert body["course_name"] == "EE301" and body["credits"] == 4
    assert body["task_type"] == "endsem" and body["done"] is False


def test_list_is_sorted_by_priority_highest_first(client):
    headers = auth_headers(client)
    cid = add_course(client, headers, credits=4).json()["id"]
    add_task(client, headers, cid, title="small quiz", weightage=5, days=1)      # 5 x 4 / 1  = 20.0
    add_task(client, headers, cid, title="big project", weightage=40, days=30)   # 160 / 30   = 5.33
    add_task(client, headers, cid, title="midsem", weightage=30, days=3)         # 120 / 3    = 40.0
    titles = [t["title"] for t in client.get("/tasks", headers=headers).json()]
    assert titles == ["midsem", "small quiz", "big project"]


def test_same_task_ranks_higher_in_the_course_with_more_credits(client):
    headers = auth_headers(client)
    big = add_course(client, headers, "Big", 4).json()["id"]
    small = add_course(client, headers, "Small", 2).json()["id"]
    add_task(client, headers, small, title="in small course", weightage=20, days=4)
    add_task(client, headers, big, title="in big course", weightage=20, days=4)
    titles = [t["title"] for t in client.get("/tasks", headers=headers).json()]
    assert titles == ["in big course", "in small course"]


def test_equal_priority_goes_to_earlier_deadline(client):
    headers = auth_headers(client)
    cid = add_course(client, headers, credits=1).json()["id"]
    add_task(client, headers, cid, title="later", weightage=20, days=4)    # 5.0
    add_task(client, headers, cid, title="sooner", weightage=10, days=2)   # 5.0
    titles = [t["title"] for t in client.get("/tasks", headers=headers).json()]
    assert titles == ["sooner", "later"]


def test_changing_weightage_changes_priority_and_order(client):
    headers = auth_headers(client)
    cid = add_course(client, headers, credits=1).json()["id"]
    a = add_task(client, headers, cid, title="a", weightage=10, days=5).json()  # 2.0
    add_task(client, headers, cid, title="b", weightage=20, days=5)             # 4.0
    assert [t["title"] for t in client.get("/tasks", headers=headers).json()] == ["b", "a"]
    updated = client.patch(f"/tasks/{a['id']}", json={"weightage": 50}, headers=headers)
    assert updated.status_code == 200 and updated.json()["priority"] == 10.0
    assert [t["title"] for t in client.get("/tasks", headers=headers).json()] == ["a", "b"]


def test_filter_by_course(client):
    headers = auth_headers(client)
    one = add_course(client, headers, "One").json()["id"]
    two = add_course(client, headers, "Two").json()["id"]
    add_task(client, headers, one, title="in one")
    add_task(client, headers, two, title="in two")
    titles = [t["title"] for t in client.get(f"/tasks?course_id={two}", headers=headers).json()]
    assert titles == ["in two"]


def test_move_task_to_another_course(client):
    headers = auth_headers(client)
    one = add_course(client, headers, "One", 2).json()["id"]
    two = add_course(client, headers, "Two", 4).json()["id"]
    task = add_task(client, headers, one, weightage=10, days=2).json()  # 10 x 2 / 2 = 10.0
    moved = client.patch(f"/tasks/{task['id']}", json={"course_id": two}, headers=headers).json()
    assert moved["course_name"] == "Two" and moved["priority"] == 20.0


def test_done_tasks_are_hidden_unless_asked_for(client):
    headers = auth_headers(client)
    cid = add_course(client, headers).json()["id"]
    task = add_task(client, headers, cid).json()
    client.patch(f"/tasks/{task['id']}", json={"done": True}, headers=headers)
    assert client.get("/tasks", headers=headers).json() == []
    assert len(client.get("/tasks?show_done=true", headers=headers).json()) == 1


def test_delete_task(client):
    headers = auth_headers(client)
    cid = add_course(client, headers).json()["id"]
    task = add_task(client, headers, cid).json()
    assert client.delete(f"/tasks/{task['id']}", headers=headers).status_code == 204
    assert client.get("/tasks?show_done=true", headers=headers).json() == []
    assert client.delete(f"/tasks/{task['id']}", headers=headers).status_code == 404


def test_users_cannot_see_or_change_each_others_tasks(client):
    amit = auth_headers(client, "amit@example.com")
    friend = auth_headers(client, "friend@example.com")
    cid = add_course(client, amit).json()["id"]
    task = add_task(client, amit, cid, title="private").json()

    assert client.get("/tasks", headers=friend).json() == []
    assert client.patch(f"/tasks/{task['id']}", json={"done": True}, headers=friend).status_code == 404
    assert client.delete(f"/tasks/{task['id']}", headers=friend).status_code == 404
    assert len(client.get("/tasks", headers=amit).json()) == 1


def test_cannot_move_a_task_into_someone_elses_course(client):
    amit = auth_headers(client, "amit@example.com")
    friend = auth_headers(client, "friend@example.com")
    mine = add_course(client, amit, "Mine").json()["id"]
    theirs = add_course(client, friend, "Theirs").json()["id"]
    task = add_task(client, amit, mine).json()
    assert client.patch(f"/tasks/{task['id']}", json={"course_id": theirs}, headers=amit).status_code == 404


def test_invalid_input_is_rejected(client):
    headers = auth_headers(client)
    cid = add_course(client, headers).json()["id"]
    assert add_task(client, headers, cid, weightage=101).status_code == 422
    assert add_task(client, headers, cid, weightage=-1).status_code == 422
    assert add_task(client, headers, cid, task_type="homework").status_code == 422
    assert add_task(client, headers, cid, title="   ").status_code == 422
    assert add_task(client, headers, 9999).status_code == 404  # course does not exist
    bad_date = client.post(
        "/tasks", json={"title": "x", "course_id": cid, "weightage": 5, "deadline": "not-a-date"}, headers=headers
    )
    assert bad_date.status_code == 422
    task = add_task(client, headers, cid).json()
    assert client.patch(f"/tasks/{task['id']}", json={"weightage": None}, headers=headers).status_code == 422
