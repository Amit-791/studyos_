"""Semesters: a student groups their courses by semester, and one semester is the current one."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from auth import get_current_user
from database import get_db
from models import Course, Semester, User
from schemas import SemesterCreate, SemesterOut, SemesterUpdate

router = APIRouter(prefix="/semesters", tags=["semesters"])


def get_current_semester(db: Session, user: User) -> Semester:
    """The user's current semester. Signup creates one, so the fallbacks below only matter for
    accounts that somehow have none."""
    semester = db.scalar(select(Semester).where(Semester.user_id == user.id, Semester.is_current.is_(True)))
    if semester is None:
        semester = db.scalar(
            select(Semester)
            .where(Semester.user_id == user.id)
            .order_by(Semester.number.desc(), Semester.id.desc())
        )
        if semester is None:
            semester = Semester(user_id=user.id, number=1, label="")
            db.add(semester)
        semester.is_current = True
        db.commit()
        db.refresh(semester)
    return semester


def get_own_semester(db: Session, user: User, semester_id: int) -> Semester:
    # Filtering by user_id too means another user's semester looks like it does not exist.
    semester = db.scalar(select(Semester).where(Semester.id == semester_id, Semester.user_id == user.id))
    if semester is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Semester not found.")
    return semester


def _make_current(db: Session, user: User, semester: Semester) -> None:
    db.execute(update(Semester).where(Semester.user_id == user.id).values(is_current=False))
    semester.is_current = True


def _totals(db: Session, semester_ids: list[int]) -> dict[int, tuple[int, float]]:
    """(course count, total credits) for each semester, in one query."""
    if not semester_ids:
        return {}
    rows = db.execute(
        select(Course.semester_id, func.count(Course.id), func.coalesce(func.sum(Course.credits), 0.0))
        .where(Course.semester_id.in_(semester_ids))
        .group_by(Course.semester_id)
    ).all()
    return {sid: (count, float(credits)) for sid, count, credits in rows}


def _out(semester: Semester, totals: dict[int, tuple[int, float]]) -> SemesterOut:
    count, credits = totals.get(semester.id, (0, 0.0))
    return SemesterOut(
        id=semester.id,
        number=semester.number,
        label=semester.label,
        is_current=semester.is_current,
        course_count=count,
        total_credits=credits,
    )


@router.post("", response_model=SemesterOut, status_code=status.HTTP_201_CREATED)
def create_semester(body: SemesterCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    semester = Semester(user_id=user.id, number=body.number, label=body.label)
    db.add(semester)
    db.flush()
    if body.make_current:
        _make_current(db, user, semester)
    db.commit()
    db.refresh(semester)
    return _out(semester, {})


@router.get("", response_model=list[SemesterOut])
def list_semesters(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_current_semester(db, user)  # makes sure one exists
    semesters = db.scalars(
        select(Semester).where(Semester.user_id == user.id).order_by(Semester.number, Semester.id)
    ).all()
    totals = _totals(db, [s.id for s in semesters])
    return [_out(s, totals) for s in semesters]


@router.patch("/{semester_id}", response_model=SemesterOut)
def update_semester(
    semester_id: int,
    body: SemesterUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    semester = get_own_semester(db, user, semester_id)
    changes = body.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if value is None:
            raise HTTPException(422, f"'{field}' cannot be null.")
    if changes.get("is_current") is False:
        raise HTTPException(422, "To change your current semester, make another semester current instead.")

    if "number" in changes:
        semester.number = changes["number"]
    if "label" in changes:
        semester.label = changes["label"]
    if changes.get("is_current"):
        _make_current(db, user, semester)
    db.commit()
    db.refresh(semester)
    return _out(semester, _totals(db, [semester.id]))


@router.delete("/{semester_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_semester(semester_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Deletes the semester with its courses and tasks. The current semester cannot be deleted."""
    semester = get_own_semester(db, user, semester_id)
    if semester.is_current:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This is your current semester. Make another semester current before deleting it.",
        )
    db.delete(semester)
    db.commit()
