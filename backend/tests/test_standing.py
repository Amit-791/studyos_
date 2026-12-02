from helpers import add_course, add_task, auth_headers
from standing import compute_standing, risk_factor, risk_note


# ---------- the arithmetic on its own ----------

def test_earned_graded_and_remaining():
    s = compute_standing([(20, 80), (30, None)], target=None)
    assert s["earned"] == 16.0          # 20 x 80 / 100
    assert s["graded_weight"] == 20.0
    assert s["remaining_weight"] == 80.0
    assert s["current_average"] == 80.0
    assert s["max_possible"] == 96.0    # 16 earned + 80 still to win
    assert s["status"] is None and s["required_on_remaining"] is None


def test_reachable_target_says_what_is_needed():
    s = compute_standing([(20, 80), (30, None)], target=70)
    assert s["status"] == "reachable"
    assert s["required_on_remaining"] == 67.5   # (70 - 16) / 80 x 100


def test_target_already_secured():
    s = compute_standing([(60, 100)], target=50)
    assert s["status"] == "secured" and s["required_on_remaining"] == 0.0


def test_unreachable_target():
    s = compute_standing([(50, 0)], target=90)   # earned 0, only 50 left to win
    assert s["status"] == "unreachable"
    assert s["required_on_remaining"] == 180.0


def test_missed_target_when_everything_is_graded():
    s = compute_standing([(100, 40)], target=50)
    assert s["status"] == "missed" and s["required_on_remaining"] is None


def test_no_scores_means_no_average():
    s = compute_standing([(20, None), (30, None)], target=60)
    assert s["current_average"] is None
    assert s["earned"] == 0.0 and s["remaining_weight"] == 100.0
    assert s["required_on_remaining"] == 60.0


def test_empty_course():
    s = compute_standing([], target=70)
    assert s["earned"] == 0.0 and s["required_on_remaining"] == 70.0


def test_warning_when_weightage_is_over_100():
    assert compute_standing([(60, None), (60, None)], None)["warning"] == (
        "The weightage of your tasks adds up to 120%, which is more than 100%."
    )
    assert compute_standing([(60, None), (40, None)], None)["warning"] is None


def test_risk_factor_values():
    assert risk_factor(compute_standing([(20, 50)], None)) == 1.0                      # no target
    assert risk_factor(compute_standing([(60, 100)], 50)) == 0.25                      # secured
    assert risk_factor(compute_standing([(100, 40)], 50)) == 0.25                      # nothing left to win
    assert risk_factor(compute_standing([(40, 100), (60, None)], 100)) == 1.5          # needs all of what is left
    assert risk_factor(compute_standing([(50, 0)], 90)) == 1.5                         # unreachable is capped
    assert risk_factor(compute_standing([(20, 50)], 58)) == 1.1                        # needs 60% of the rest


def test_risk_notes():
    assert risk_note(compute_standing([(20, 50)], None)) is None
    assert risk_note(compute_standing([(60, 100)], 50)) == "target already secured"
    assert risk_note(compute_standing([(100, 40)], 50)) == "no marks left to gain"
    assert risk_note(compute_standing([(20, 50)], 58)) == "needs 60% on the rest"


# ---------- through the API ----------

def test_standing_route(client):
    headers = auth_headers(client)
    cid = add_course(client, headers, "EE301", 4, target_percent=70).json()["id"]
    add_task(client, headers, cid, title="quiz", weightage=20, score_percent=80)
    add_task(client, headers, cid, title="endsem", weightage=30)

    rows = client.get("/courses/standing", headers=headers).json()
    assert len(rows) == 1
    row = rows[0]
    assert row["name"] == "EE301" and row["credits"] == 4
    assert row["earned"] == 16.0 and row["graded_weight"] == 20.0
    assert row["status"] == "reachable" and row["required_on_remaining"] == 67.5


def test_standing_route_needs_login_and_is_private(client):
    assert client.get("/courses/standing").status_code == 401
    amit = auth_headers(client, "amit@example.com")
    friend = auth_headers(client, "friend@example.com")
    add_course(client, amit, "Secret", 4, target_percent=50)
    assert client.get("/courses/standing", headers=friend).json() == []


def test_course_target_can_be_set_and_cleared(client):
    headers = auth_headers(client)
    course = add_course(client, headers).json()
    assert course["target_percent"] is None
    set_ = client.patch(f"/courses/{course['id']}", json={"target_percent": 75}, headers=headers)
    assert set_.json()["target_percent"] == 75
    cleared = client.patch(f"/courses/{course['id']}", json={"target_percent": None}, headers=headers)
    assert cleared.status_code == 200 and cleared.json()["target_percent"] is None
    assert client.patch(f"/courses/{course['id']}", json={"credits": None}, headers=headers).status_code == 422
    assert client.patch(f"/courses/{course['id']}", json={"target_percent": 101}, headers=headers).status_code == 422


# ---------- the target changes the task priority ----------

def test_secured_target_lowers_priority_and_says_why(client):
    headers = auth_headers(client)
    cid = add_course(client, headers, credits=4, target_percent=50).json()["id"]
    add_task(client, headers, cid, title="already graded", weightage=60, score_percent=100)  # earned 60 >= 50
    add_task(client, headers, cid, title="extra", weightage=40, days=2)                      # 40 x 4 / 2 = 80
    task = client.get("/tasks", headers=headers).json()[0]
    assert task["priority"] == 20.0 and task["risk_factor"] == 0.25
    assert task["why"] == "40% of grade x 4 credits, 2 days left, target already secured (x0.25)"


def test_at_risk_target_raises_priority(client):
    headers = auth_headers(client)
    cid = add_course(client, headers, credits=2, target_percent=58).json()["id"]
    add_task(client, headers, cid, title="graded", weightage=20, score_percent=50)   # earned 10
    add_task(client, headers, cid, title="pending", weightage=30, days=3)            # 30 x 2 = 60
    task = client.get("/tasks", headers=headers).json()[0]
    # needs (58 - 10) / 80 = 60% of what is left -> factor 1.1 -> 60 x 1.1 / 3 = 22
    assert task["risk_factor"] == 1.1 and task["priority"] == 22.0
    assert task["why"] == "30% of grade x 2 credits, 3 days left, needs 60% on the rest (x1.1)"


def test_course_without_target_is_unchanged(client):
    headers = auth_headers(client)
    cid = add_course(client, headers, credits=4).json()["id"]
    add_task(client, headers, cid, weightage=40, days=2)
    task = client.get("/tasks", headers=headers).json()[0]
    assert task["priority"] == 80.0 and task["risk_factor"] == 1.0
    assert task["why"] == "40% of grade x 4 credits, 2 days left"


def test_target_only_affects_its_own_course(client):
    headers = auth_headers(client)
    safe = add_course(client, headers, "Safe", 4, target_percent=10).json()["id"]
    plain = add_course(client, headers, "Plain", 4).json()["id"]
    add_task(client, headers, safe, title="safe course task", weightage=60, score_percent=100)
    add_task(client, headers, safe, title="in safe", weightage=20, days=2)
    add_task(client, headers, plain, title="in plain", weightage=20, days=2)
    titles = [t["title"] for t in client.get("/tasks", headers=headers).json()]
    assert titles == ["in plain", "in safe"]   # the secured course drops below the other one
