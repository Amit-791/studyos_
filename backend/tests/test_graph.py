from helpers import add_course, add_task, auth_headers


def setup(client, h, n=3, **extra):
    course = add_course(client, h).json()
    return [add_task(client, h, course["id"], title=f"T{i}", days=5 + i, estimated_hours=4, **extra).json() for i in range(n)]


def dep(client, h, task, on):
    return client.post("/graph/deps", json={"task_id": task["id"], "depends_on_id": on["id"]}, headers=h)


def test_add_and_list_dependency(client):
    h = auth_headers(client)
    a, b, c = setup(client, h)
    assert dep(client, h, b, a).status_code == 201
    assert dep(client, h, c, b).status_code == 201
    g = client.get("/graph", headers=h).json()
    level = {n["title"]: n["level"] for n in g["nodes"]}
    assert level == {"T0": 0, "T1": 1, "T2": 2}
    blocked = {n["title"]: n["blocked"] for n in g["nodes"]}
    assert blocked == {"T0": False, "T1": True, "T2": True}
    assert len(g["edges"]) == 2


def test_finishing_the_prerequisite_unblocks(client):
    h = auth_headers(client)
    a, b, _ = setup(client, h)
    dep(client, h, b, a)
    client.patch(f"/tasks/{a['id']}", json={"done": True}, headers=h)
    g = client.get("/graph", headers=h).json()
    assert {n["title"]: n["blocked"] for n in g["nodes"]}["T1"] is False


def test_loops_self_dependency_and_duplicates_are_refused(client):
    h = auth_headers(client)
    a, b, c = setup(client, h)
    assert dep(client, h, a, a).status_code == 422
    dep(client, h, b, a)
    dep(client, h, c, b)
    assert dep(client, h, a, c).status_code == 409  # a -> c -> b -> a would be a loop
    assert dep(client, h, b, a).status_code == 409  # already there


def test_remove_dependency(client):
    h = auth_headers(client)
    a, b, _ = setup(client, h)
    dep_id = dep(client, h, b, a).json()["id"]
    assert client.delete(f"/graph/deps/{dep_id}", headers=h).status_code == 204
    assert client.get("/graph", headers=h).json()["edges"] == []
    assert client.delete(f"/graph/deps/{dep_id}", headers=h).status_code == 404


def test_cannot_use_other_users_tasks(client):
    a = auth_headers(client, "a@example.com")
    b = auth_headers(client, "b@example.com")
    ta = setup(client, a, 2)
    tb = setup(client, b, 1)
    assert dep(client, b, tb[0], ta[0]).status_code == 404
    assert client.get("/graph", headers=b).json()["edges"] == []
    dep_id = dep(client, a, ta[1], ta[0]).json()["id"]
    assert client.delete(f"/graph/deps/{dep_id}", headers=b).status_code == 404


def test_deleting_a_task_removes_its_dependencies(client):
    h = auth_headers(client)
    a, b, _ = setup(client, h)
    dep(client, h, b, a)
    client.delete(f"/tasks/{a['id']}", headers=h)
    assert client.get("/graph", headers=h).json()["edges"] == []


def test_dependency_makes_the_plan_wait(client):
    h = auth_headers(client)
    course = add_course(client, h).json()
    first = add_task(client, h, course["id"], title="Notes", days=5, estimated_hours=16).json()
    second = add_task(client, h, course["id"], title="Assignment", days=1, estimated_hours=2).json()
    # the assignment is due first, but needs the notes done: it cannot be done in time
    dep(client, h, second, first)
    plan = client.get("/plan", headers=h).json()
    assert [x["title"] for x in plan["late"]] == ["Assignment"]
    assert plan["late"][0]["blocked_by_prerequisite"] is True


def test_what_if_delay_causes_trouble_downstream(client):
    h = auth_headers(client)
    course = add_course(client, h).json()
    a = add_task(client, h, course["id"], title="Read", days=6, estimated_hours=4).json()
    b = add_task(client, h, course["id"], title="Report", days=7, estimated_hours=8).json()
    dep(client, h, b, a)
    res = client.post("/graph/whatif", json={"task_id": a["id"], "delay_days": 6}, headers=h).json()
    assert [x["title"] for x in res["newly_late"]] == ["Report"]
    assert res["downstream_task_ids"] == [b["id"]]
    assert "miss" in res["verdict"]
    assert res["scenario_late_count"] > res["baseline_late_count"]


def test_what_if_small_delay_is_fine(client):
    h = auth_headers(client)
    course = add_course(client, h).json()
    a = add_task(client, h, course["id"], title="Read", days=20, estimated_hours=2).json()
    res = client.post("/graph/whatif", json={"task_id": a["id"], "delay_days": 1}, headers=h).json()
    assert res["newly_late"] == []
    assert "No effect" in res["verdict"] or "afford" in res["verdict"]


def test_what_if_validation_and_privacy(client):
    a = auth_headers(client, "a@example.com")
    b = auth_headers(client, "b@example.com")
    ta = setup(client, a, 1)[0]
    assert client.post("/graph/whatif", json={"task_id": ta["id"], "delay_days": 0}, headers=a).status_code == 422
    assert client.post("/graph/whatif", json={"task_id": ta["id"], "delay_days": 2}, headers=b).status_code == 404
    client.patch(f"/tasks/{ta['id']}", json={"done": True}, headers=a)
    assert client.post("/graph/whatif", json={"task_id": ta["id"], "delay_days": 2}, headers=a).status_code == 422
