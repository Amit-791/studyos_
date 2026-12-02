"""SGPA / CGPA predictor. Uses the expected grade you set on each course."""
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import get_current_user
from database import get_db
from grading import GRADE_SCALE, MAX_POINTS, combined_cgpa, required_sgpa, sgpa
from models import Course, User
from schemas import CgpaOut, PreviousResults
from semesters import get_current_semester

router = APIRouter(tags=["cgpa"])


@router.get("/grading-scale")
def grading_scale():
    """Grade letters and their points, best first. Public: it holds no personal data."""
    return GRADE_SCALE


def build_cgpa(db: Session, user: User, target_cgpa: float | None) -> CgpaOut:
    semester = get_current_semester(db, user)  # the predictor is about this semester only
    courses = db.scalars(select(Course).where(Course.semester_id == semester.id)).all()
    graded = [(c.credits, c.expected_grade) for c in courses if c.expected_grade]
    graded_credits = sum(credits for credits, _ in graded)
    total_credits = sum(c.credits for c in courses)

    sem_gpa = sgpa(graded)
    cgpa = None
    if sem_gpa is not None:
        cgpa = combined_cgpa(user.prev_cgpa, user.prev_credits, sem_gpa, graded_credits)

    required = None
    target_status = None
    if target_cgpa is not None and total_credits > 0:
        required = required_sgpa(target_cgpa, user.prev_cgpa, user.prev_credits, total_credits)
        target_status = "secured" if required <= 0 else "reachable" if required <= MAX_POINTS else "unreachable"

    def r(value):
        return None if value is None else round(value, 2)

    return CgpaOut(
        prev_cgpa=user.prev_cgpa,
        prev_credits=user.prev_credits,
        graded_credits=graded_credits,
        total_credits=total_credits,
        courses_missing_grade=len(courses) - len(graded),
        sgpa=r(sem_gpa),
        cgpa=r(cgpa),
        target_cgpa=target_cgpa,
        required_sgpa=r(required),
        target_status=target_status,
    )


@router.get("/cgpa", response_model=CgpaOut)
def get_cgpa(
    target_cgpa: float | None = Query(None, ge=0, le=MAX_POINTS, description="CGPA you want to finish with"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return build_cgpa(db, user, target_cgpa)


@router.put("/cgpa/previous", response_model=CgpaOut)
def save_previous_results(
    body: PreviousResults,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Save your CGPA and credits from earlier semesters."""
    user.prev_cgpa = body.cgpa
    user.prev_credits = body.credits
    db.commit()
    return build_cgpa(db, user, None)


@router.delete("/cgpa/previous", status_code=status.HTTP_204_NO_CONTENT)
def clear_previous_results(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    user.prev_cgpa = None
    user.prev_credits = None
    db.commit()
