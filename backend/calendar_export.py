"""Download your deadlines (and optionally your study plan) as a calendar file."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import get_current_user
from courses import semester_or_current
from database import get_db
from ics import all_day_event, calendar
from models import Course, Task, User
from plan import plan_inputs, resolve_today
from planner import build_plan

router = APIRouter(prefix="/calendar", tags=["calendar"])


@router.get("/export.ics")
def export_calendar(
    semester_id: int | None = Query(None, description="Default: your current semester"),
    include_plan: bool = Query(False, description="Also add your study plan as all-day events"),
    today: date | None = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    today = resolve_today(today)
    semester = semester_or_current(db, user, semester_id)
    tasks = db.scalars(
        select(Task)
        .join(Course, Task.course_id == Course.id)
        .where(Task.user_id == user.id, Course.semester_id == semester.id, Task.done.is_(False))
        .order_by(Task.deadline, Task.id)
    ).all()

    events = []
    for t in tasks:
        events.append(
            all_day_event(
                uid=f"task-{t.id}@studyos",
                day=t.deadline,
                summary=f"{t.course.name}: {t.title} (due)",
                description=f"{t.weightage:g}% of the grade, {t.course.credits:g} credits.",
            )
        )
    if include_plan:
        plan = build_plan(plan_inputs(db, user, semester.id, today), today, user.daily_hours, horizon_days=90)
        for day in plan["days"]:
            for block in day["blocks"]:
                events.append(
                    all_day_event(
                        uid=f"plan-{block['task_id']}-{day['date'].isoformat()}@studyos",
                        day=day["date"],
                        summary=f"Study {block['hours']:g}h: {block['title']}",
                        description=block["course_name"],
                    )
                )
    return Response(
        content=calendar(events),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="studyos.ics"'},
    )
