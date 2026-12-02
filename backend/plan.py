"""The study plan route: turns your tasks, deadlines and daily hours into a day-by-day schedule."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import get_current_user
from courses import semester_or_current
from database import get_db
from models import Course, Task, TaskDependency, User
from planner import PlanTask, build_plan, default_hours
from priority import priority_score
from standing import course_standing, risk_factor

router = APIRouter(prefix="/plan", tags=["plan"])


def resolve_today(today: date | None) -> date:
    """The client sends its own local date (the server may be in another time zone). Anything far
    from the server's date is refused, so nobody can use it to shift the plan by months."""
    server = date.today()
    if today is None:
        return server
    if abs((today - server).days) > 2:
        raise HTTPException(422, "That date does not match today's date.")
    return today


def plan_inputs(db: Session, user: User, semester_id: int | None, today: date) -> list[PlanTask]:
    """The unfinished tasks of a semester as planner input (hours, priority, prerequisites)."""
    semester = semester_or_current(db, user, semester_id)
    rows = db.scalars(
        select(Task)
        .join(Course, Task.course_id == Course.id)
        .where(Task.user_id == user.id, Course.semester_id == semester.id, Task.done.is_(False))
    ).all()
    ids = {t.id for t in rows}

    prereqs: dict[int, set[int]] = {}
    if ids:
        for dep in db.scalars(select(TaskDependency).where(TaskDependency.task_id.in_(ids))):
            if dep.depends_on_id in ids:  # a prerequisite that is already done no longer blocks anything
                prereqs.setdefault(dep.task_id, set()).add(dep.depends_on_id)

    factors: dict[int, float] = {}
    out = []
    for task in rows:
        course = task.course
        if course.id not in factors:
            factors[course.id] = risk_factor(course_standing(course))
        out.append(
            PlanTask(
                id=task.id,
                title=task.title,
                course_name=course.name,
                deadline=task.deadline,
                hours=task.estimated_hours or default_hours(task.task_type, course.difficulty),
                priority=priority_score(task.weightage, course.credits, task.deadline, today, factors[course.id]),
                prereqs=prereqs.get(task.id, set()),
            )
        )
    return out


@router.get("")
def get_plan(
    semester_id: int | None = Query(None, description="Default: your current semester"),
    days: int = Query(28, ge=7, le=90, description="How many days ahead to show"),
    today: date | None = Query(None, description="Your local date, YYYY-MM-DD"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    today = resolve_today(today)
    tasks = plan_inputs(db, user, semester_id, today)
    plan = build_plan(tasks, today, user.daily_hours, horizon_days=days)
    plan["daily_hours"] = user.daily_hours
    plan["today"] = today
    plan["task_count"] = len(tasks)
    plan["finish_dates"] = {str(k): v for k, v in plan["finish_dates"].items()}
    return plan
