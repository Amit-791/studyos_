import pytest

from grading import GRADE_SCALE, combined_cgpa, required_sgpa, sgpa
from helpers import add_course, auth_headers


# ---------- the arithmetic on its own ----------

def test_sgpa_is_credit_weighted():
    assert sgpa([(4, "AA"), (2, "CC")]) == pytest.approx((4 * 10 + 2 * 6) / 6)
    assert sgpa([(3, "BB")]) == 8
    assert sgpa([]) is None


def test_combined_cgpa_weights_each_semester_by_credits():
    assert combined_cgpa(8.0, 40, 9.0, 20) == pytest.approx((8 * 40 + 9 * 20) / 60)
    assert combined_cgpa(None, None, 9.0, 20) == 9.0      # first semester
    assert combined_cgpa(8.0, 0, 9.0, 20) == 9.0


def test_required_sgpa():
    # to finish on 8.2 after 40 earlier credits at 8.0 and 9 credits now
    assert required_sgpa(8.2, 8.0, 40, 9) == pytest.approx((8.2 * 49 - 8 * 40) / 9)
    assert required_sgpa(8.0, None, None, 9) == 8.0


def test_the_scale_has_ten_at_the_top_and_zero_for_fail():
    assert GRADE_SCALE["AA"] == 10 and GRADE_SCALE["F"] == 0


# ---------- the routes ----------

def test_grading_scale_is_public(client):
    response = client.get("/grading-scale")
    assert response.status_code == 200
    body = response.json()
    assert body["AA"] == 10 and list(body)[0] == "AA"


def test_cgpa_needs_login(client):
    assert client.get("/cgpa").status_code == 401
    assert client.put("/cgpa/previous", json={"cgpa": 8, "credits": 40}).status_code == 401


def test_no_courses_gives_empty_results(client):
    headers = auth_headers(client)
    body = client.get("/cgpa", headers=headers).json()
    assert body["sgpa"] is None and body["cgpa"] is None and body["total_credits"] == 0


def test_sgpa_from_expected_grades(client):
    headers = auth_headers(client)
    add_course(client, headers, "A", 4, expected_grade="AA")
    add_course(client, headers, "B", 2, expected_grade="CC")
    body = client.get("/cgpa", headers=headers).json()
    assert body["sgpa"] == 8.67                 # (40 + 12) / 6
    assert body["cgpa"] == 8.67                 # no earlier semesters yet
    assert body["graded_credits"] == 6 and body["courses_missing_grade"] == 0


def test_cgpa_includes_earlier_semesters(client):
    headers = auth_headers(client)
    add_course(client, headers, "A", 4, expected_grade="AA")
    add_course(client, headers, "B", 2, expected_grade="CC")
    saved = client.put("/cgpa/previous", json={"cgpa": 8.0, "credits": 40}, headers=headers)
    assert saved.status_code == 200
    body = client.get("/cgpa", headers=headers).json()
    assert body["prev_cgpa"] == 8.0 and body["prev_credits"] == 40
    assert body["cgpa"] == 8.09                 # (8 x 40 + 8.667 x 6) / 46


def test_courses_without_a_grade_are_counted_but_not_used(client):
    headers = auth_headers(client)
    add_course(client, headers, "A", 4, expected_grade="AA")
    add_course(client, headers, "B", 3)
    body = client.get("/cgpa", headers=headers).json()
    assert body["sgpa"] == 10 and body["courses_missing_grade"] == 1
    assert body["graded_credits"] == 4 and body["total_credits"] == 7


def test_setting_and_clearing_a_course_grade(client):
    headers = auth_headers(client)
    course = add_course(client, headers, "A", 4).json()
    client.patch(f"/courses/{course['id']}", json={"expected_grade": "BB"}, headers=headers)
    assert client.get("/cgpa", headers=headers).json()["sgpa"] == 8
    client.patch(f"/courses/{course['id']}", json={"expected_grade": None}, headers=headers)
    assert client.get("/cgpa", headers=headers).json()["sgpa"] is None


def test_unknown_grade_letters_are_rejected(client):
    headers = auth_headers(client)
    assert add_course(client, headers, "A", 4, expected_grade="ZZ").status_code == 422
    course = add_course(client, headers, "B", 4).json()
    assert client.patch(f"/courses/{course['id']}", json={"expected_grade": "A+"}, headers=headers).status_code == 422


def test_required_sgpa_for_a_target_cgpa(client):
    headers = auth_headers(client)
    add_course(client, headers, "A", 4, expected_grade="AA")
    add_course(client, headers, "B", 2, expected_grade="CC")
    add_course(client, headers, "C", 3)                                   # total credits this semester: 9
    client.put("/cgpa/previous", json={"cgpa": 8.0, "credits": 40}, headers=headers)

    reachable = client.get("/cgpa?target_cgpa=8.2", headers=headers).json()
    assert reachable["required_sgpa"] == 9.09 and reachable["target_status"] == "reachable"   # (8.2 x 49 - 320) / 9

    unreachable = client.get("/cgpa?target_cgpa=8.5", headers=headers).json()
    assert unreachable["required_sgpa"] == 10.72 and unreachable["target_status"] == "unreachable"

    secured = client.get("/cgpa?target_cgpa=6", headers=headers).json()
    assert secured["required_sgpa"] < 0 and secured["target_status"] == "secured"


def test_target_without_courses_gives_no_answer(client):
    headers = auth_headers(client)
    body = client.get("/cgpa?target_cgpa=8", headers=headers).json()
    assert body["required_sgpa"] is None and body["target_status"] is None


def test_invalid_previous_results_and_target(client):
    headers = auth_headers(client)
    assert client.put("/cgpa/previous", json={"cgpa": 11, "credits": 40}, headers=headers).status_code == 422
    assert client.put("/cgpa/previous", json={"cgpa": 8, "credits": -1}, headers=headers).status_code == 422
    assert client.get("/cgpa?target_cgpa=11", headers=headers).status_code == 422


def test_previous_results_can_be_cleared(client):
    headers = auth_headers(client)
    client.put("/cgpa/previous", json={"cgpa": 8.0, "credits": 40}, headers=headers)
    assert client.delete("/cgpa/previous", headers=headers).status_code == 204
    body = client.get("/cgpa", headers=headers).json()
    assert body["prev_cgpa"] is None and body["prev_credits"] is None


def test_each_user_has_their_own_cgpa_data(client):
    amit = auth_headers(client, "amit@example.com")
    friend = auth_headers(client, "friend@example.com")
    add_course(client, amit, "A", 4, expected_grade="AA")
    client.put("/cgpa/previous", json={"cgpa": 9.0, "credits": 30}, headers=amit)
    other = client.get("/cgpa", headers=friend).json()
    assert other["sgpa"] is None and other["prev_cgpa"] is None and other["total_credits"] == 0
