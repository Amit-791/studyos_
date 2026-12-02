from pathlib import Path

from curriculum_parser import CurriculumError, parse_curriculum
from helpers import add_course, auth_headers, list_semesters
import pytest

PDF = Path(__file__).parent / "fixtures" / "ee_curriculum.pdf"


@pytest.fixture(scope="module")
def parsed():
    return parse_curriculum(PDF.read_bytes())


def by_number(parsed, n):
    return next(s for s in parsed["semesters"] if s["number"] == n)


def test_finds_all_eight_semesters(parsed):
    assert [s["number"] for s in parsed["semesters"]] == [1, 2, 3, 4, 5, 6, 7, 8]


def test_every_semester_total_matches_the_pdf(parsed):
    assert parsed["warnings"] == []
    assert [s["printed_total"] for s in parsed["semesters"]] == [18, 18, 19, 18, 21, 18, 15, 15]
    for s in parsed["semesters"]:
        assert sum(c["credits"] for c in s["courses"]) == s["printed_total"]


def test_branch_is_read_from_the_title(parsed):
    assert parsed["branch_hint"] == "Electrical Engineering"


def test_wrapped_names_are_joined(parsed):
    names = [c["name"] for c in by_number(parsed, 3)["courses"]]
    assert "Measurements and Instrumentation" in names
    assert "Data Structures and Algorithms (DSA)" in names
    assert "Introduction to Electrical Engineering" in names


def test_credits_and_non_graded(parsed):
    sem1 = {c["name"]: c for c in by_number(parsed, 1)["courses"]}
    assert sem1["Introduction to Computer Science"]["credits"] == 4
    assert sem1["Communication Skills"]["credits"] == 0
    assert sem1["Communication Skills"]["non_graded_credits"] == 1
    assert sem1["Social Connect and responsibilities"]["non_graded_credits"] == 0.5
    assert sem1["Physics"]["credits"] == 3 and sem1["Physics"]["non_graded_credits"] == 0


def test_elective_ranges_are_split(parsed):
    sem8 = [c["name"] for c in by_number(parsed, 8)["courses"]]
    assert "Open Elective 3" in sem8 and "Open Elective 4" in sem8
    assert all(c["is_placeholder"] for c in by_number(parsed, 8)["courses"] if "Elective" in c["name"])
    assert sum(c["credits"] for c in by_number(parsed, 8)["courses"]) == 15


def test_rejects_non_pdf():
    with pytest.raises(CurriculumError):
        parse_curriculum(b"hello, not a pdf")


def _pdf(text=None):
    """A tiny PDF made on the fly. With no text it is a blank page, like a scan with no text layer."""
    reportlab = pytest.importorskip("reportlab.pdfgen.canvas")
    import io

    buf = io.BytesIO()
    c = reportlab.Canvas(buf)
    if text:
        c.drawString(72, 700, text)
    c.save()
    return buf.getvalue()


def test_blank_pdf_is_called_a_scan():
    with pytest.raises(CurriculumError, match="scan or a photo"):
        parse_curriculum(_pdf())


def test_pdf_without_plan_table():
    with pytest.raises(CurriculumError, match="semester-wise course table"):
        parse_curriculum(_pdf("Just some text about the department."))


# ---------- the routes ----------

def upload(client, headers, data, name="c.pdf"):
    return client.post("/curriculum/scan", files={"file": (name, data, "application/pdf")}, headers=headers)


def test_scan_needs_login(client):
    assert client.post("/curriculum/scan", files={"file": ("c.pdf", b"%PDF", "application/pdf")}).status_code == 401


def test_scan_returns_draft_and_saves_nothing(client):
    h = auth_headers(client)
    res = upload(client, h, PDF.read_bytes())
    assert res.status_code == 200
    assert len(res.json()["semesters"]) == 8
    assert client.get("/courses", headers=h).json() == []


def test_scan_rejects_bad_files(client):
    h = auth_headers(client)
    assert upload(client, h, b"not a pdf").status_code == 422
    assert upload(client, h, b"%PDF" + b"0" * (5 * 1024 * 1024 + 1)).status_code == 413


def import_body(number=3, names=("Circuit Theory", "Signals and Systems"), credits=3):
    return {"semesters": [{"number": number, "courses": [{"name": n, "credits": credits} for n in names]}]}


def test_apply_creates_semester_and_courses(client):
    h = auth_headers(client)
    res = client.post("/curriculum/apply", json=import_body(), headers=h)
    assert res.status_code == 201
    assert res.json() == {"semesters_created": 1, "courses_added": 2, "courses_skipped": 0}
    sems = list_semesters(client, h)
    assert [s["number"] for s in sems] == [1, 3] or sorted(s["number"] for s in sems) == [1, 3]
    three = next(s for s in sems if s["number"] == 3)
    assert three["course_count"] == 2 and three["is_current"] is False


def test_apply_uses_existing_semester_and_skips_duplicates(client):
    h = auth_headers(client)
    add_course(client, h, name="Circuit Theory")  # lives in the starting Semester 1
    res = client.post("/curriculum/apply", json=import_body(number=1), headers=h)
    assert res.json() == {"semesters_created": 0, "courses_added": 1, "courses_skipped": 1}
    again = client.post("/curriculum/apply", json=import_body(number=1), headers=h)
    assert again.json()["courses_added"] == 0


def test_apply_is_all_or_nothing(client):
    h = auth_headers(client)
    body = import_body()
    body["semesters"][0]["courses"].append({"name": "Bad", "credits": 0})
    assert client.post("/curriculum/apply", json=body, headers=h).status_code == 422
    assert [s["number"] for s in list_semesters(client, h)] == [1]


def test_apply_saves_branch_only_if_empty(client):
    h = auth_headers(client)
    body = {**import_body(), "branch": "Electrical Engineering"}
    client.post("/curriculum/apply", json=body, headers=h)
    assert client.get("/profile", headers=h).json()["branch"] == "Electrical Engineering"
    client.post("/curriculum/apply", json={**import_body(number=4), "branch": "Mechanical"}, headers=h)
    assert client.get("/profile", headers=h).json()["branch"] == "Electrical Engineering"


def test_apply_needs_at_least_one_course(client):
    h = auth_headers(client)
    res = client.post("/curriculum/apply", json={"semesters": [{"number": 3, "courses": []}]}, headers=h)
    assert res.status_code == 422


def test_apply_only_touches_own_account(client):
    a = auth_headers(client, "a@example.com")
    b = auth_headers(client, "b@example.com")
    client.post("/curriculum/apply", json=import_body(), headers=a)
    assert all(s["course_count"] == 0 for s in list_semesters(client, b))
