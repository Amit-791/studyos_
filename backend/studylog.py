"""Study log: how long the student actually studied, compared with the hours they planned per week."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import get_current_user
from courses import get_own_course, semester_or_current
from database import get_db
from models import Course, StudyLog, Task, User
from plan import resolve_today
from schemas import _clean_name

router = APIRouter(prefix="/study-log", tags=["study log"])


class LogCreate(BaseModel):
    course_id: int
    task_id: int | None = None
    day: date | None = Field(default=None, description="Default: today")
    minutes: int = Field(ge=5, le=720)
    note: str | None = Field(default=None, max_length=200)

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return _clean_name(value, "Note")


def _out(log: StudyLog, course_name: str) -> dict:
    return {
        "id": log.id,
        "course_id": log.course_id,
        "course_name": course_name,
        "task_id": log.task_id,
        "day": log.day,
        "minutes": log.minutes,
        "note": log.note,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def add_log(
    body: LogCreate,
    today: date | None = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    now = resolve_today(today)
    course = get_own_course(db, user, body.course_id)
    if body.task_id is not None:
        task = db.scalar(select(Task).where(Task.id == body.task_id, Task.user_id == user.id))
        if task is None or task.course_id != course.id:
            raise HTTPException(422, "That task is not in this course.")
    day = body.day or now
    if day > now:
        raise HTTPException(422, "You cannot log study time in the future.")
    if (now - day).days > 365:
        raise HTTPException(422, "That date is too far in the past.")
    log = StudyLog(user_id=user.id, course_id=course.id, task_id=body.task_id, day=day, minutes=body.minutes, note=body.note)
    db.add(log)
    db.commit()
    return _out(log, course.name)


@router.get("")
def list_logs(
    days: int = Query(14, ge=1, le=365),
    today: date | None = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    now = resolve_today(today)
    rows = db.execute(
        select(StudyLog, Course.name)
        .join(Course, StudyLog.course_id == Course.id)
        .where(StudyLog.user_id == user.id, StudyLog.day > now - timedelta(days=days))
        .order_by(StudyLog.day.desc(), StudyLog.id.desc())
    ).all()
    return [_out(log, name) for log, name in rows]


@router.delete("/{log_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_log(log_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    log = db.scalar(select(StudyLog).where(StudyLog.id == log_id, StudyLog.user_id == user.id))
    if log is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entry not found.")
    db.delete(log)
    db.commit()


@router.get("/summary")
def summary(
    semester_id: int | None = Query(None),
    today: date | None = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """This week (Monday to Sunday): minutes studied per course against the planned hours per week, plus a streak."""
    now = resolve_today(today)
    monday = now - timedelta(days=now.weekday())
    semester = semester_or_current(db, user, semester_id)
    courses = db.scalars(select(Course).where(Course.semester_id == semester.id).order_by(Course.name)).all()

    week_logs = db.scalars(
        select(StudyLog).where(StudyLog.user_id == user.id, StudyLog.day >= monday, StudyLog.day <= monday + timedelta(days=6))
    ).all()
    per_course: dict[int, int] = {}
    per_day: dict[date, int] = {}
    for log in week_logs:
        per_course[log.course_id] = per_course.get(log.course_id, 0) + log.minutes
        per_day[log.day] = per_day.get(log.day, 0) + log.minutes

    rows = []
    for c in courses:
        minutes = per_course.get(c.id, 0)
        target = round(c.hours_per_week * 60) if c.hours_per_week else None
        rows.append(
            {
                "course_id": c.id,
                "course_name": c.name,
                "minutes": minutes,
                "target_minutes": target,
                "percent_of_target": round(100 * minutes / target) if target else None,
            }
        )

    # streak: consecutive days with any study logged, counting back from today (or yesterday if today is empty)
    logged_days = set(db.scalars(select(StudyLog.day).where(StudyLog.user_id == user.id, StudyLog.day > now - timedelta(days=400))))
    cursor = now if now in logged_days else now - timedelta(days=1)
    streak = 0
    while cursor in logged_days:
        streak += 1
        cursor -= timedelta(days=1)

    return {
        "week_start": monday,
        "courses": rows,
        "total_minutes": sum(per_course.values()),
        "days": [{"date": monday + timedelta(days=i), "minutes": per_day.get(monday + timedelta(days=i), 0)} for i in range(7)],
        "streak_days": streak,
    }
