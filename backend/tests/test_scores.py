from helpers import add_course, add_task, auth_headers


def test_task_can_be_created_already_graded(client):
    headers = auth_headers(client)
    cid = add_course(client, headers).json()["id"]
    task = add_task(client, headers, cid, weightage=20, score_percent=85).json()
    assert task["score_percent"] == 85 and task["done"] is True
    assert client.get("/tasks", headers=headers).json() == []                       # finished, so hidden
    assert len(client.get("/tasks?show_done=true", headers=headers).json()) == 1


def test_adding_a_score_finishes_the_task(client):
    headers = auth_headers(client)
    cid = add_course(client, headers).json()["id"]
    task = add_task(client, headers, cid).json()
    assert task["score_percent"] is None and task["done"] is False
    updated = client.patch(f"/tasks/{task['id']}", json={"score_percent": 70}, headers=headers).json()
    assert updated["score_percent"] == 70 and updated["done"] is True


def test_explicit_done_false_is_respected(client):
    headers = auth_headers(client)
    cid = add_course(client, headers).json()["id"]
    task = add_task(client, headers, cid).json()
    updated = client.patch(
        f"/tasks/{task['id']}", json={"score_percent": 70, "done": False}, headers=headers
    ).json()
    assert updated["score_percent"] == 70 and updated["done"] is False


def test_resaving_the_same_score_does_not_reopen_or_reclose(client):
    headers = auth_headers(client)
    cid = add_course(client, headers).json()["id"]
    task = add_task(client, headers, cid, score_percent=60).json()           # created graded and done
    client.patch(f"/tasks/{task['id']}", json={"done": False}, headers=headers)  # user undoes it
    again = client.patch(f"/tasks/{task['id']}", json={"score_percent": 60, "title": "renamed"}, headers=headers).json()
    assert again["done"] is False and again["title"] == "renamed"            # same score: done is left alone


def test_score_can_be_cleared(client):
    headers = auth_headers(client)
    cid = add_course(client, headers).json()["id"]
    task = add_task(client, headers, cid, score_percent=60).json()
    cleared = client.patch(f"/tasks/{task['id']}", json={"score_percent": None}, headers=headers)
    assert cleared.status_code == 200 and cleared.json()["score_percent"] is None
    assert cleared.json()["done"] is True   # clearing the score does not reopen the task


def test_invalid_scores_are_rejected(client):
    headers = auth_headers(client)
    cid = add_course(client, headers).json()["id"]
    assert add_task(client, headers, cid, score_percent=101).status_code == 422
    assert add_task(client, headers, cid, score_percent=-1).status_code == 422
    task = add_task(client, headers, cid).json()
    assert client.patch(f"/tasks/{task['id']}", json={"score_percent": 150}, headers=headers).status_code == 422
    # other fields still cannot be null
    assert client.patch(f"/tasks/{task['id']}", json={"weightage": None}, headers=headers).status_code == 422
    assert client.patch(f"/tasks/{task['id']}", json={"done": None}, headers=headers).status_code == 422


def test_scoring_changes_the_course_standing(client):
    headers = auth_headers(client)
    cid = add_course(client, headers, target_percent=60).json()["id"]
    task = add_task(client, headers, cid, weightage=40).json()
    before = client.get("/courses/standing", headers=headers).json()[0]
    assert before["earned"] == 0.0 and before["required_on_remaining"] == 60.0
    client.patch(f"/tasks/{task['id']}", json={"score_percent": 75}, headers=headers)
    after = client.get("/courses/standing", headers=headers).json()[0]
    assert after["earned"] == 30.0 and after["graded_weight"] == 40.0
    assert after["required_on_remaining"] == 50.0   # (60 - 30) / 60 x 100
