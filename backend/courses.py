"""Routes for a user's own courses. Every route needs login."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from auth import get_current_user
from database import get_db
from models import Course, Semester, User
from schemas import CourseCreate, CourseOut, CourseStanding, CourseUpdate
from semesters import get_current_semester, get_own_semester
from standing import course_standing

router = APIRouter(prefix="/courses", tags=["courses"])

# These cannot be sent as null. Everything else (code, hours, class size, target, grade) can be cleared.
NOT_NULL = {"name", "credits", "difficulty", "semester_id"}


def get_own_course(db: Session, user: User, course_id: int) -> Course:
    # Filtering by user_id too means another user's course looks like it does not exist.
    course = db.scalar(select(Course).where(Course.id == course_id, Course.user_id == user.id))
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found.")
    return course


def semester_or_current(db: Session, user: User, semester_id: int | None) -> Semester:
    """The semester asked for, or the current one when none is given."""
    if semester_id is None:
        return get_current_semester(db, user)
    return get_own_semester(db, user, semester_id)


def _name_taken(db: Session, semester_id: int, name: str, ignore_id: int | None = None) -> bool:
    query = select(Course.id).where(Course.semester_id == semester_id, func.lower(Course.name) == name.lower())
    if ignore_id is not None:
        query = query.where(Course.id != ignore_id)
    return db.scalar(query) is not None


@router.post("", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def create_course(body: CourseCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    semester = semester_or_current(db, user, body.semester_id)
    if _name_taken(db, semester.id, body.name):
        raise HTTPException(status.HTTP_409_CONFLICT, "You already have a course with this name in this semester.")
    course = Course(user_id=user.id, semester_id=semester.id, **body.model_dump(exclude={"semester_id"}))
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


@router.get("", response_model=list[CourseOut])
def list_courses(
    semester_id: int | None = Query(None, description="Leave out for your current semester"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    semester = semester_or_current(db, user, semester_id)
    return db.scalars(select(Course).where(Course.semester_id == semester.id).order_by(Course.name)).all()


@router.get("/standing", response_model=list[CourseStanding])
def course_standings(
    semester_id: int | None = Query(None, description="Leave out for your current semester"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """For each course: marks earned so far, and what you still need to reach your target."""
    semester = semester_or_current(db, user, semester_id)
    courses = db.scalars(select(Course).where(Course.semester_id == semester.id).order_by(Course.name)).all()
    return [
        CourseStanding(course_id=c.id, name=c.name, credits=c.credits, **course_standing(c)) for c in courses
    ]


@router.patch("/{course_id}", response_model=CourseOut)
def update_course(
    course_id: int,
    body: CourseUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    course = get_own_course(db, user, course_id)
    changes = body.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if value is None and field in NOT_NULL:
            raise HTTPException(422, f"'{field}' cannot be null.")
    if "semester_id" in changes:
        get_own_semester(db, user, changes["semester_id"])  # 404 if it is not one of your semesters

    if "name" in changes or "semester_id" in changes:
        target_semester = changes.get("semester_id", course.semester_id)
        target_name = changes.get("name", course.name)
        if _name_taken(db, target_semester, target_name, ignore_id=course.id):
            raise HTTPException(status.HTTP_409_CONFLICT, "You already have a course with this name in that semester.")

    for field, value in changes.items():
        setattr(course, field, value)
    db.commit()
    db.refresh(course)
    return course


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(course_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Deletes the course and all of its tasks."""
    db.delete(get_own_course(db, user, course_id))
    db.commit()
