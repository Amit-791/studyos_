"""Reads the semester-wise plan table out of a typed curriculum PDF.

It does NOT do OCR: a scanned PDF has no text, and is rejected. The result is only a draft; the
student always checks and edits it before anything is saved.

The table it looks for has two semesters side by side, with the columns
    Cat | Course | LTP | CH | NC | GC        (NC = non-graded credits, GC = graded credits)
and course names that wrap over several rows. A new course starts on every row that has a
category code (IE, PC, ...), so the rows are regrouped on that.
"""
import io
import re

import pdfplumber

MAX_PAGES = 80
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12}
SEMESTER_RE = re.compile(r"^\s*([IVX]{1,4})\s+Semester\s*$", re.IGNORECASE)
CATEGORY_RE = re.compile(r"^[A-Z]{2}$")
RANGE_RE = re.compile(r"^(?P<base>.*?)(?P<a>\d+)\s*-\s*(?P<b>\d+)\s*$")
NUMBER_RE = re.compile(r"^\d+(\.\d+)?$")


class CurriculumError(Exception):
    """A problem the student can understand, shown to them as it is."""


def _text(cell) -> str:
    return re.sub(r"\s+", " ", (cell or "").replace("\n", " ")).strip()


def _number(cell) -> float | None:
    value = _text(cell)
    return float(value) if NUMBER_RE.match(value) else None


def _join_fragments(parts: list[str]) -> str:
    """Joins the pieces of a wrapped course name. A one or two letter lowercase piece is the tail
    of a word that was cut in the middle ('Instrumentatio' + 'n')."""
    name = ""
    for part in parts:
        if not name:
            name = part
        elif re.fullmatch(r"[a-z]{1,2}", part):
            name += part
        else:
            name += " " + part
    return re.sub(r"\s*/\s*", "/", name).strip()


def _half_rows(table: list[list], start: int):
    for row in table:
        cells = [(row[start + i] if start + i < len(row) else "") for i in range(6)]
        yield [_text(c) for c in cells]


def _parse_half(table: list[list], start: int) -> tuple[int | None, list[dict], float | None]:
    """Returns (semester number, courses, stated total) for one side of a table."""
    number = None
    total = None
    groups: list[dict] = []
    for cat, course, ltp, ch, nc, gc in _half_rows(table, start):
        for cell in (cat, course):
            match = SEMESTER_RE.match(cell)
            if match and match.group(1).upper() in ROMAN:
                number = ROMAN[match.group(1).upper()]
        if cat.lower() == "total":
            total = _number(gc) if _number(gc) is not None else total
            continue
        if cat == "Cat" or SEMESTER_RE.match(cat) or SEMESTER_RE.match(course) or cat.lower().startswith(("summer", "essential", "grand")):
            continue
        if CATEGORY_RE.match(cat):
            groups.append({"category": cat, "parts": [], "ltp": "", "nc": None, "gc": None})
        if not groups:
            continue
        group = groups[-1]
        if course:
            group["parts"].append(course)
        if ltp and not group["ltp"]:
            group["ltp"] = ltp
        group["nc"] = group["nc"] if group["nc"] is not None else _number(nc)
        group["gc"] = group["gc"] if group["gc"] is not None else _number(gc)

    courses = []
    for g in groups:
        name = _join_fragments(g["parts"])
        if not name:
            continue
        graded = g["gc"] is not None
        credits = g["gc"] if graded else g["nc"]
        if credits is None:
            continue
        courses.append(
            {"name": name, "category": g["category"], "ltp": g["ltp"], "credits": credits, "graded": graded}
        )
    return number, courses, total


def _split_electives(courses: list[dict]) -> list[dict]:
    """'Open Elective 3-4' with 6 credits is really two courses of 3 credits each."""
    out = []
    for c in courses:
        match = RANGE_RE.match(c["name"])
        if match and c["category"] in {"PE", "OE"}:
            first, last = int(match["a"]), int(match["b"])
            count = last - first + 1
            if 1 < count <= 6 and c["credits"] % count == 0:
                for n in range(first, last + 1):
                    out.append({**c, "name": f"{match['base']}{n}".strip(), "credits": c["credits"] / count})
                continue
        out.append(c)
    return out


def parse_curriculum(pdf_bytes: bytes) -> dict:
    if not pdf_bytes.startswith(b"%PDF"):
        raise CurriculumError("This does not look like a PDF file.")
    try:
        pdf = pdfplumber.open(io.BytesIO(pdf_bytes))
    except Exception:
        raise CurriculumError("This PDF could not be opened. It may be damaged or password protected.")

    semesters: dict[int, dict] = {}
    any_text = False
    branch_hint = None
    with pdf:
        if len(pdf.pages) > MAX_PAGES:
            raise CurriculumError(f"This PDF has {len(pdf.pages)} pages, which is more than the {MAX_PAGES} allowed.")
        for page in pdf.pages:
            text = page.extract_text() or ""
            if text.strip():
                any_text = True
            if branch_hint is None:
                found = re.search(r"Department of ([A-Za-z][A-Za-z &,-]{2,60}?)\s*(?:\(|\n|$)", text)
                branch_hint = found.group(1).strip() if found else None
            if "Semester" not in text or "GC" not in text:
                continue
            for table in page.extract_tables():
                width = max((len(r) for r in table), default=0)
                halves = [0, 6] if width >= 12 else [0]
                for start in halves:
                    number, courses, total = _parse_half(table, start)
                    if number is None or not courses:
                        continue
                    sem = semesters.setdefault(number, {"number": number, "courses": [], "stated_total": None})
                    sem["courses"].extend(_split_electives(courses))
                    if total is not None:
                        sem["stated_total"] = total

    if not any_text:
        raise CurriculumError(
            "This PDF has no text in it, so it looks like a scan or a photo. Upload the typed (not scanned) version, "
            "or add your courses by hand."
        )
    if not semesters:
        raise CurriculumError(
            "I could not find a semester-wise course table in this PDF. You can add your courses by hand."
        )

    result = []
    warnings = []
    for number in sorted(semesters):
        sem = semesters[number]
        graded_total = sum(c["credits"] for c in sem["courses"] if c["graded"])
        stated = sem["stated_total"]
        if stated is not None and abs(graded_total - stated) > 0.01:
            warnings.append(
                f"Semester {number}: I found {graded_total:g} credits but the PDF says {stated:g}. "
                "Please check that semester carefully."
            )
        result.append(
            {
                "number": number,
                "printed_total": stated,
                "courses": [
                    {
                        "name": c["name"],
                        "category": c["category"],
                        "ltp": c["ltp"],
                        "credits": c["credits"] if c["graded"] else 0,
                        "non_graded_credits": 0 if c["graded"] else c["credits"],
                        "is_placeholder": c["category"] in {"PE", "OE"},
                    }
                    for c in sem["courses"]
                ],
            }
        )
    return {"semesters": result, "warnings": warnings, "branch_hint": branch_hint}
