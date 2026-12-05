"""Small helpers shared by the test files."""
import re
from datetime import date, timedelta


def in_days(n: int) -> str:
    return (date.today() + timedelta(days=n)).isoformat()


def username_for(name):
    """'amit@example.com' -> 'amit' (older tests still pass e-mail looking names)."""
    base = re.sub(r"[^a-z0-9_.]", "_", name.split("@")[0].lower())
    return base if len(base) >= 3 else base + "_u"


def auth_headers(client, email="amit@example.com"):
    username = username_for(email)
    client.post("/auth/signup", json={"username": username, "password": "Strong#Pass1"})
    token = client.post("/auth/login", json={"username": username, "password": "Strong#Pass1"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def add_course(client, headers, name="EE301", credits=4, **extra):
    return client.post("/courses", json={"name": name, "credits": credits, **extra}, headers=headers)


def add_task(client, headers, course_id, title="Task", weightage=10, days=5, **extra):
    body = {"title": title, "course_id": course_id, "weightage": weightage, "deadline": in_days(days), **extra}
    return client.post("/tasks", json=body, headers=headers)


def add_semester(client, headers, number=2, label="", make_current=False):
    return client.post(
        "/semesters",
        json={"number": number, "label": label, "make_current": make_current},
        headers=headers,
    )


def list_semesters(client, headers):
    return client.get("/semesters", headers=headers).json()
