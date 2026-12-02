from helpers import add_course, add_semester, add_task, auth_headers, list_semesters


def current(client, headers):
    return next(s for s in list_semesters(client, headers) if s["is_current"])


def test_semesters_need_login(client):
    assert client.get("/semesters").status_code == 401
    assert client.post("/semesters", json={"number": 2}).status_code == 401


def test_signup_creates_a_current_semester(client):
    headers = auth_headers(client)
    semesters = list_semesters(client, headers)
    assert len(semesters) == 1
    assert semesters[0]["number"] == 1 and semesters[0]["is_current"] is True
    assert semesters[0]["course_count"] == 0 and semesters[0]["total_credits"] == 0


def test_create_and_list_in_semester_order(client):
    headers = auth_headers(client)
    add_semester(client, headers, 3, "Autumn 2026")
    add_semester(client, headers, 2, "Spring 2026")
    listed = list_semesters(client, headers)
    assert [s["number"] for s in listed] == [1, 2, 3]
    assert listed[2]["label"] == "Autumn 2026"
    assert [s["is_current"] for s in listed] == [True, False, False]   # creating does not switch


def test_create_with_make_current(client):
    headers = auth_headers(client)
    created = add_semester(client, headers, 3, make_current=True).json()
    assert created["is_current"] is True
    assert current(client, headers)["id"] == created["id"]
    assert sum(s["is_current"] for s in list_semesters(client, headers)) == 1


def test_make_current_moves_the_flag(client):
    headers = auth_headers(client)
    other = add_semester(client, headers, 2).json()
    updated = client.patch(f"/semesters/{other['id']}", json={"is_current": True}, headers=headers)
    assert updated.status_code == 200 and updated.json()["is_current"] is True
    assert [s["is_current"] for s in list_semesters(client, headers)] == [False, True]


def test_current_cannot_be_switched_off_directly(client):
    headers = auth_headers(client)
    only = list_semesters(client, headers)[0]
    response = client.patch(f"/semesters/{only['id']}", json={"is_current": False}, headers=headers)
    assert response.status_code == 422
    assert current(client, headers)["id"] == only["id"]


def test_edit_number_and_label(client):
    headers = auth_headers(client)
    sem = list_semesters(client, headers)[0]
    updated = client.patch(f"/semesters/{sem['id']}", json={"number": 3, "label": "  Autumn 2026 "}, headers=headers).json()
    assert updated["number"] == 3 and updated["label"] == "Autumn 2026"
    assert client.patch(f"/semesters/{sem['id']}", json={"number": None}, headers=headers).status_code == 422


def test_invalid_semesters_are_rejected(client):
    headers = auth_headers(client)
    assert add_semester(client, headers, 0).status_code == 422
    assert add_semester(client, headers, 13).status_code == 422
    assert add_semester(client, headers, 2, "x" * 51).status_code == 422
    sem = list_semesters(client, headers)[0]
    assert client.patch(f"/semesters/{sem['id']}", json={"number": 20}, headers=headers).status_code == 422


def test_current_semester_cannot_be_deleted(client):
    headers = auth_headers(client)
    sem = list_semesters(client, headers)[0]
    assert client.delete(f"/semesters/{sem['id']}", headers=headers).status_code == 409
    assert len(list_semesters(client, headers)) == 1


def test_deleting_a_semester_deletes_its_courses_and_tasks(client):
    headers = auth_headers(client)
    other = add_semester(client, headers, 2).json()
    keep = add_course(client, headers, "Keep", 4).json()                                  # current semester
    gone = add_course(client, headers, "Gone", 3, semester_id=other["id"]).json()
    add_task(client, headers, keep["id"], title="kept task")
    add_task(client, headers, gone["id"], title="lost task")
    assert client.delete(f"/semesters/{other['id']}", headers=headers).status_code == 204
    assert [s["number"] for s in list_semesters(client, headers)] == [1]
    titles = [t["title"] for t in client.get("/tasks?show_done=true", headers=headers).json()]
    assert titles == ["kept task"]
    assert client.get(f"/courses?semester_id={other['id']}", headers=headers).status_code == 404


def test_counts_and_credits_in_the_list(client):
    headers = auth_headers(client)
    add_course(client, headers, "A", 4)
    add_course(client, headers, "B", 2.5)
    first = list_semesters(client, headers)[0]
    assert first["course_count"] == 2 and first["total_credits"] == 6.5


def test_users_cannot_touch_each_others_semesters(client):
    amit = auth_headers(client, "amit@example.com")
    friend = auth_headers(client, "friend@example.com")
    mine = add_semester(client, amit, 5).json()
    assert client.patch(f"/semesters/{mine['id']}", json={"label": "hacked"}, headers=friend).status_code == 404
    assert client.delete(f"/semesters/{mine['id']}", headers=friend).status_code == 404
    assert client.get(f"/courses?semester_id={mine['id']}", headers=friend).status_code == 404
    assert client.get(f"/courses/standing?semester_id={mine['id']}", headers=friend).status_code == 404
    assert client.get(f"/tasks?semester_id={mine['id']}", headers=friend).status_code == 404
    assert add_course(client, friend, "Sneaky", 4, semester_id=mine["id"]).status_code == 404
    assert len(list_semesters(client, friend)) == 1


# ---------- courses and semesters ----------

def test_new_courses_go_to_the_current_semester(client):
    headers = auth_headers(client)
    new_current = add_semester(client, headers, 3, make_current=True).json()
    course = add_course(client, headers, "EE301").json()
    assert course["semester_id"] == new_current["id"]


def test_courses_are_listed_per_semester(client):
    headers = auth_headers(client)
    first = current(client, headers)
    second = add_semester(client, headers, 2).json()
    add_course(client, headers, "In first", 4)
    add_course(client, headers, "In second", 3, semester_id=second["id"])
    assert [c["name"] for c in client.get("/courses", headers=headers).json()] == ["In first"]
    assert [c["name"] for c in client.get(f"/courses?semester_id={second['id']}", headers=headers).json()] == ["In second"]
    assert [c["name"] for c in client.get(f"/courses?semester_id={first['id']}", headers=headers).json()] == ["In first"]


def test_same_course_name_is_allowed_in_different_semesters_only(client):
    headers = auth_headers(client)
    second = add_semester(client, headers, 2).json()
    assert add_course(client, headers, "Maths", 4).status_code == 201
    assert add_course(client, headers, "maths", 4).status_code == 409                       # same semester
    assert add_course(client, headers, "Maths", 4, semester_id=second["id"]).status_code == 201


def test_move_a_course_to_another_semester(client):
    headers = auth_headers(client)
    second = add_semester(client, headers, 2).json()
    course = add_course(client, headers, "Maths", 4).json()
    moved = client.patch(f"/courses/{course['id']}", json={"semester_id": second["id"]}, headers=headers)
    assert moved.status_code == 200 and moved.json()["semester_id"] == second["id"]
    assert client.get("/courses", headers=headers).json() == []
    assert client.patch(f"/courses/{course['id']}", json={"semester_id": None}, headers=headers).status_code == 422
    assert client.patch(f"/courses/{course['id']}", json={"semester_id": 9999}, headers=headers).status_code == 404


def test_moving_into_a_semester_with_the_same_course_name_is_rejected(client):
    headers = auth_headers(client)
    second = add_semester(client, headers, 2).json()
    add_course(client, headers, "Maths", 4, semester_id=second["id"])
    course = add_course(client, headers, "Maths", 4).json()
    response = client.patch(f"/courses/{course['id']}", json={"semester_id": second["id"]}, headers=headers)
    assert response.status_code == 409


def test_tasks_list_follows_the_current_semester(client):
    headers = auth_headers(client)
    second = add_semester(client, headers, 2).json()
    one = add_course(client, headers, "One", 4).json()
    two = add_course(client, headers, "Two", 4, semester_id=second["id"]).json()
    add_task(client, headers, one["id"], title="in sem 1")
    add_task(client, headers, two["id"], title="in sem 2")

    assert [t["title"] for t in client.get("/tasks", headers=headers).json()] == ["in sem 1"]
    assert [t["title"] for t in client.get(f"/tasks?semester_id={second['id']}", headers=headers).json()] == ["in sem 2"]
    assert [t["title"] for t in client.get(f"/tasks?course_id={two['id']}", headers=headers).json()] == ["in sem 2"]

    client.patch(f"/semesters/{second['id']}", json={"is_current": True}, headers=headers)
    assert [t["title"] for t in client.get("/tasks", headers=headers).json()] == ["in sem 2"]


def test_cgpa_uses_the_current_semester_only(client):
    headers = auth_headers(client)
    second = add_semester(client, headers, 2).json()
    add_course(client, headers, "Old", 4, expected_grade="F")
    add_course(client, headers, "New", 4, expected_grade="AA", semester_id=second["id"])
    assert client.get("/cgpa", headers=headers).json()["sgpa"] == 0
    client.patch(f"/semesters/{second['id']}", json={"is_current": True}, headers=headers)
    body = client.get("/cgpa", headers=headers).json()
    assert body["sgpa"] == 10 and body["total_credits"] == 4


def test_standing_defaults_to_current_and_can_be_chosen(client):
    headers = auth_headers(client)
    second = add_semester(client, headers, 2).json()
    add_course(client, headers, "Old", 4, target_percent=60)
    add_course(client, headers, "New", 3, target_percent=70, semester_id=second["id"])
    assert [r["name"] for r in client.get("/courses/standing", headers=headers).json()] == ["Old"]
    chosen = client.get(f"/courses/standing?semester_id={second['id']}", headers=headers).json()
    assert [r["name"] for r in chosen] == ["New"]
