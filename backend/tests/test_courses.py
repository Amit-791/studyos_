from helpers import add_course, add_task, auth_headers


def test_courses_need_login(client):
    assert client.get("/courses").status_code == 401
    assert client.post("/courses", json={"name": "EE301", "credits": 4}).status_code == 401


def test_create_and_list_courses(client):
    headers = auth_headers(client)
    assert add_course(client, headers, "EE301", 4).status_code == 201
    assert add_course(client, headers, "CS201", 3).status_code == 201
    listed = client.get("/courses", headers=headers).json()
    assert [(c["name"], c["credits"]) for c in listed] == [("CS201", 3), ("EE301", 4)]


def test_duplicate_course_name_is_rejected_ignoring_case(client):
    headers = auth_headers(client)
    assert add_course(client, headers, "EE301").status_code == 201
    assert add_course(client, headers, "ee301").status_code == 409


def test_two_users_can_have_the_same_course_name(client):
    assert add_course(client, auth_headers(client, "amit@example.com")).status_code == 201
    assert add_course(client, auth_headers(client, "friend@example.com")).status_code == 201


def test_invalid_courses_are_rejected(client):
    headers = auth_headers(client)
    assert add_course(client, headers, credits=0).status_code == 422
    assert add_course(client, headers, credits=-2).status_code == 422
    assert add_course(client, headers, credits=13).status_code == 422
    assert add_course(client, headers, name="   ").status_code == 422


def test_update_course_credits_changes_task_priority(client):
    headers = auth_headers(client)
    course = add_course(client, headers, credits=2).json()
    add_task(client, headers, course["id"], weightage=10, days=2)  # 10 x 2 / 2 = 10.0
    assert client.get("/tasks", headers=headers).json()[0]["priority"] == 10.0
    client.patch(f"/courses/{course['id']}", json={"credits": 4}, headers=headers)
    assert client.get("/tasks", headers=headers).json()[0]["priority"] == 20.0


def test_rename_to_an_existing_name_is_rejected(client):
    headers = auth_headers(client)
    add_course(client, headers, "EE301")
    other = add_course(client, headers, "CS201").json()
    assert client.patch(f"/courses/{other['id']}", json={"name": "ee301"}, headers=headers).status_code == 409
    assert client.patch(f"/courses/{other['id']}", json={"name": "CS201"}, headers=headers).status_code == 200


def test_deleting_a_course_deletes_its_tasks(client):
    headers = auth_headers(client)
    keep = add_course(client, headers, "CS201").json()
    gone = add_course(client, headers, "EE301").json()
    add_task(client, headers, keep["id"], title="keep me")
    add_task(client, headers, gone["id"], title="delete me")
    assert client.delete(f"/courses/{gone['id']}", headers=headers).status_code == 204
    titles = [t["title"] for t in client.get("/tasks?show_done=true", headers=headers).json()]
    assert titles == ["keep me"]


def test_users_cannot_touch_each_others_courses(client):
    amit = auth_headers(client, "amit@example.com")
    friend = auth_headers(client, "friend@example.com")
    course = add_course(client, amit).json()
    assert client.get("/courses", headers=friend).json() == []
    assert client.patch(f"/courses/{course['id']}", json={"credits": 1}, headers=friend).status_code == 404
    assert client.delete(f"/courses/{course['id']}", headers=friend).status_code == 404
    assert add_task(client, friend, course["id"]).status_code == 404  # cannot add a task to it either
