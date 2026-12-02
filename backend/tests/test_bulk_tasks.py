from helpers import add_course, add_task, auth_headers, in_days


def row(course_id, title, weightage=10, days=5, **extra):
    return {"title": title, "course_id": course_id, "weightage": weightage, "deadline": in_days(days), **extra}


def bulk(client, headers, rows):
    return client.post("/tasks/bulk", json={"tasks": rows}, headers=headers)


def test_bulk_needs_login(client):
    assert client.post("/tasks/bulk", json={"tasks": [row(1, "x")]}).status_code == 401


def test_bulk_creates_every_task_in_order(client):
    headers = auth_headers(client)
    cid = add_course(client, headers, credits=4).json()["id"]
    response = bulk(client, headers, [
        row(cid, "Quiz 1", 5, 10, task_type="quiz"),
        row(cid, "Midsem", 25, 15, task_type="midsem"),
        row(cid, "Endsem", 40, 60, task_type="endsem"),
    ])
    assert response.status_code == 201
    created = response.json()
    assert [t["title"] for t in created] == ["Quiz 1", "Midsem", "Endsem"]       # the order you sent
    assert [t["task_type"] for t in created] == ["quiz", "midsem", "endsem"]
    assert created[1]["priority"] == 6.67                                       # 25 x 4 / 15
    assert len(client.get("/tasks", headers=headers).json()) == 3


def test_bulk_works_across_several_courses(client):
    headers = auth_headers(client)
    one = add_course(client, headers, "One", 4).json()["id"]
    two = add_course(client, headers, "Two", 2).json()["id"]
    created = bulk(client, headers, [row(one, "a"), row(two, "b")]).json()
    assert {t["course_name"] for t in created} == {"One", "Two"}


def test_bulk_graded_rows_are_finished(client):
    headers = auth_headers(client)
    cid = add_course(client, headers).json()["id"]
    created = bulk(client, headers, [row(cid, "graded", 10, score_percent=80), row(cid, "pending")]).json()
    assert [t["done"] for t in created] == [True, False]


def test_bulk_is_all_or_nothing_on_invalid_data(client):
    headers = auth_headers(client)
    cid = add_course(client, headers).json()["id"]
    response = bulk(client, headers, [row(cid, "fine"), row(cid, "bad", weightage=150)])
    assert response.status_code == 422
    assert client.get("/tasks?show_done=true", headers=headers).json() == []


def test_bulk_is_all_or_nothing_on_a_foreign_course(client):
    amit = auth_headers(client, "amit@example.com")
    friend = auth_headers(client, "friend@example.com")
    mine = add_course(client, amit, "Mine").json()["id"]
    theirs = add_course(client, friend, "Theirs").json()["id"]
    response = bulk(client, amit, [row(mine, "fine"), row(theirs, "not yours")])
    assert response.status_code == 404
    assert client.get("/tasks?show_done=true", headers=amit).json() == []
    assert client.get("/tasks?show_done=true", headers=friend).json() == []


def test_bulk_size_limits(client):
    headers = auth_headers(client)
    cid = add_course(client, headers).json()["id"]
    assert bulk(client, headers, []).status_code == 422
    assert bulk(client, headers, [row(cid, f"t{i}") for i in range(31)]).status_code == 422
    assert bulk(client, headers, [row(cid, f"t{i}") for i in range(30)]).status_code == 201


def test_bulk_tasks_use_the_course_target(client):
    headers = auth_headers(client)
    cid = add_course(client, headers, credits=2, target_percent=58).json()["id"]
    add_task(client, headers, cid, title="graded", weightage=20, score_percent=50)
    created = bulk(client, headers, [row(cid, "pending", 30, 3)]).json()
    assert created[0]["risk_factor"] == 1.1 and created[0]["priority"] == 22.0
