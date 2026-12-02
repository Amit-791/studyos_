"""Upload a typed curriculum PDF, preview what was read, then save what the student confirmed."""
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from auth import get_current_user
from curriculum_parser import CurriculumError, parse_curriculum
from database import get_db
from models import Course, Semester, User
from schemas import CourseCreate

router = APIRouter(prefix="/curriculum", tags=["curriculum"])

MAX_UPLOAD_BYTES = 5 * 1024 * 1024


@router.post("/scan")
def scan(file: UploadFile = File(...), user: User = Depends(get_current_user)):
    """Reads the PDF and returns what it found. Nothing is saved here."""
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "This file is larger than 5 MB.")
    try:
        return parse_curriculum(data)
    except CurriculumError as e:
        raise HTTPException(422, str(e))


class ApplySemester(BaseModel):
    number: int = Field(ge=1, le=12)
    courses: list[CourseCreate] = Field(max_length=30)


class ApplyRequest(BaseModel):
    semesters: list[ApplySemester] = Field(min_length=1, max_length=12)
    branch: str | None = Field(default=None, min_length=1, max_length=100)


@router.post("/apply", status_code=status.HTTP_201_CREATED)
def apply(body: ApplyRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Saves the confirmed courses. Missing semesters are created, and a course whose name already
    exists in its semester is skipped, so uploading twice does no harm. All or nothing."""
    if sum(len(s.courses) for s in body.semesters) == 0:
        raise HTTPException(422, "Choose at least one course to add.")

    added = skipped = created_semesters = 0
    for item in body.semesters:
        semester = db.scalar(
            select(Semester).where(Semester.user_id == user.id, Semester.number == item.number).order_by(Semester.id)
        )
        if semester is None:
            semester = Semester(user_id=user.id, number=item.number, label="", is_current=False)
            db.add(semester)
            db.flush()
            created_semesters += 1
        existing = {
            name.lower() for name in db.scalars(select(Course.name).where(Course.semester_id == semester.id))
        }
        for course in item.courses:
            if course.name.lower() in existing:
                skipped += 1
                continue
            existing.add(course.name.lower())
            db.add(Course(user_id=user.id, semester_id=semester.id, **course.model_dump(exclude={"semester_id"})))
            added += 1

    if body.branch and not user.branch:
        user.branch = body.branch
    db.commit()
    return {"courses_added": added, "courses_skipped": skipped, "semesters_created": created_semesters}
