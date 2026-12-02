from helpers import add_course, auth_headers


def test_new_fields_have_sensible_defaults(client):
    headers = auth_headers(client)
    course = add_course(client, headers).json()
    assert course["difficulty"] == 3
    assert course["code"] is None and course["hours_per_week"] is None and course["class_strength"] is None


def test_all_the_new_fields_can_be_set(client):
    headers = auth_headers(client)
    course = add_course(
        client, headers, "Signals", 4, code=" EE301 ", difficulty=4, hours_per_week=6.5, class_strength=60
    ).json()
    assert course["code"] == "EE301"
    assert course["difficulty"] == 4 and course["hours_per_week"] == 6.5 and course["class_strength"] == 60


def test_update_and_clear_the_optional_fields(client):
    headers = auth_headers(client)
    course = add_course(client, headers, code="EE301", hours_per_week=5, class_strength=50).json()
    updated = client.patch(
        f"/courses/{course['id']}", json={"difficulty": 5, "hours_per_week": 8}, headers=headers
    ).json()
    assert updated["difficulty"] == 5 and updated["hours_per_week"] == 8 and updated["code"] == "EE301"

    cleared = client.patch(
        f"/courses/{course['id']}",
        json={"code": None, "hours_per_week": None, "class_strength": None},
        headers=headers,
    )
    assert cleared.status_code == 200
    body = cleared.json()
    assert body["code"] is None and body["hours_per_week"] is None and body["class_strength"] is None


def test_blank_code_becomes_empty(client):
    headers = auth_headers(client)
    assert add_course(client, headers, code="   ").json()["code"] is None


def test_difficulty_cannot_be_cleared_or_out_of_range(client):
    headers = auth_headers(client)
    course = add_course(client, headers).json()
    assert client.patch(f"/courses/{course['id']}", json={"difficulty": None}, headers=headers).status_code == 422
    for bad in (0, 6, -1):
        assert client.patch(f"/courses/{course['id']}", json={"difficulty": bad}, headers=headers).status_code == 422
    assert add_course(client, headers, "Other", 4, difficulty=9).status_code == 422


def test_invalid_hours_strength_and_code_are_rejected(client):
    headers = auth_headers(client)
    assert add_course(client, headers, "A", 4, hours_per_week=-1).status_code == 422
    assert add_course(client, headers, "B", 4, hours_per_week=81).status_code == 422
    assert add_course(client, headers, "C", 4, class_strength=0).status_code == 422
    assert add_course(client, headers, "D", 4, class_strength=5001).status_code == 422
    assert add_course(client, headers, "E", 4, code="x" * 21).status_code == 422
    assert add_course(client, headers, "F", 4, hours_per_week=0).status_code == 201     # zero hours is allowed
