"""Sharing a task by code: one student types in an assignment deadline, classmates add it to their own list."""
import secrets
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import ratelimit
from auth import get_current_user
from courses import get_own_course
from database import get_db
from models import SharedTask, Task, User
from tasks import get_own_task

router = APIRouter(prefix="/shared", tags=["shared tasks"])

# no 0/O or 1/I/L, so a code is easy to read out loud
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
MAX_SHARES_PER_USER = 50


class ShareCreate(BaseModel):
    task_id: int


class ShareAdd(BaseModel):
    course_id: int


def _preview(row: SharedTask, owner_email: str | None = None) -> dict:
    return {
        "code": row.code,
        "title": row.title,
        "task_type": row.task_type,
        "weightage": row.weightage,
        "deadline": row.deadline,
        "course_name": row.course_name,
    }


def _find(db: Session, code: str) -> SharedTask:
    row = db.scalar(select(SharedTask).where(SharedTask.code == code.strip().upper()))
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No shared task with that code.")
    return row


@router.post("", status_code=status.HTTP_201_CREATED)
def share_task(body: ShareCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not user.email_verified:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please verify your email before sharing tasks.")
    ratelimit.hit(f"share:{user.id}", limit=20, window=3600)
    if db.scalar(select(func.count(SharedTask.id)).where(SharedTask.owner_id == user.id)) >= MAX_SHARES_PER_USER:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have reached the limit of shared tasks. Stop sharing some first.")
    task = get_own_task(db, user, body.task_id)
    for _ in range(10):
        code = "".join(secrets.choice(ALPHABET) for _ in range(8))
        if db.scalar(select(SharedTask.id).where(SharedTask.code == code)) is None:
            break
    row = SharedTask(
        code=code,
        owner_id=user.id,
        title=task.title,
        task_type=task.task_type,
        weightage=task.weightage,
        deadline=task.deadline,
        course_name=task.course.name,
    )
    db.add(row)
    db.commit()
    return _preview(row)


@router.get("/mine")
def my_shares(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(select(SharedTask).where(SharedTask.owner_id == user.id).order_by(SharedTask.id.desc()))
    return [_preview(r) for r in rows]


@router.get("/{code}")
def preview_shared(code: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ratelimit.hit(f"share-lookup:{user.id}", limit=60, window=60)  # stops guessing codes
    return _preview(_find(db, code))


@router.post("/{code}/add", status_code=status.HTTP_201_CREATED)
def add_shared(code: str, body: ShareAdd, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ratelimit.hit(f"share-lookup:{user.id}", limit=60, window=60)
    row = _find(db, code)
    course = get_own_course(db, user, body.course_id)
    exists = db.scalar(
        select(Task.id).where(
            Task.user_id == user.id,
            Task.course_id == course.id,
            func.lower(Task.title) == row.title.lower(),
            Task.deadline == row.deadline,
        )
    )
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT, "You already have this task in that course.")
    task = Task(
        user_id=user.id,
        course_id=course.id,
        title=row.title,
        task_type=row.task_type,
        weightage=row.weightage,
        deadline=row.deadline,
    )
    db.add(task)
    db.commit()
    return {"task_id": task.id, "title": task.title, "course_name": course.name}


@router.delete("/{code}", status_code=status.HTTP_204_NO_CONTENT)
def stop_sharing(code: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.scalar(select(SharedTask).where(SharedTask.code == code.strip().upper(), SharedTask.owner_id == user.id))
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No shared task with that code.")
    db.delete(row)
    db.commit()
