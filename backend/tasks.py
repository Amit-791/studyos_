"""Routes for a user's own tasks. Every route needs login."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import get_current_user
from courses import get_own_course, semester_or_current
from database import get_db
from models import Course, Task, User
from priority import explain, priority_score
from schemas import TaskBulkCreate, TaskCreate, TaskOut, TaskUpdate
from standing import course_standing, risk_factor, risk_note

router = APIRouter(prefix="/tasks", tags=["tasks"])

# score_percent is the only field that can be sent as null (to clear it).
NOT_NULL = {"title", "course_id", "task_type", "weightage", "deadline", "done"}


def risk_for(course: Course) -> tuple[float, str | None]:
    """(factor, note) from the course target and the marks scored so far."""
    standing = course_standing(course)
    return risk_factor(standing), risk_note(standing)


def to_out(task: Task, risk: tuple[float, str | None]) -> TaskOut:
    factor, note = risk
    credits = task.course.credits
    return TaskOut(
        id=task.id,
        title=task.title,
        course_id=task.course_id,
        course_name=task.course.name,
        credits=credits,
        task_type=task.task_type,
        weightage=task.weightage,
        deadline=task.deadline,
        done=task.done,
        score_percent=task.score_percent,
        estimated_hours=task.estimated_hours,
        priority=priority_score(task.weightage, credits, task.deadline, factor=factor),
        risk_factor=factor,
        why=explain(task.weightage, credits, task.deadline, note=note, factor=factor),
    )


def get_own_task(db: Session, user: User, task_id: int) -> Task:
    task = db.scalar(select(Task).where(Task.id == task_id, Task.user_id == user.id))
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found.")
    return task


def build_task(user: User, body: TaskCreate) -> Task:
    data = body.model_dump()
    if data["score_percent"] is not None:
        data["done"] = True  # a graded task is finished
    return Task(user_id=user.id, **data)


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(body: TaskCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_own_course(db, user, body.course_id)  # 404 if it is not one of your courses
    task = build_task(user, body)
    db.add(task)
    db.commit()
    db.refresh(task)
    return to_out(task, risk_for(task.course))


@router.post("/bulk", response_model=list[TaskOut], status_code=status.HTTP_201_CREATED)
def create_tasks_bulk(body: TaskBulkCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Add several tasks at once, for example all the quizzes and exams of a course.
    Either all of them are saved or none."""
    for course_id in {t.course_id for t in body.tasks}:
        get_own_course(db, user, course_id)
    tasks = [build_task(user, t) for t in body.tasks]
    db.add_all(tasks)
    db.commit()

    risks: dict[int, tuple[float, str | None]] = {}  # worked out once per course
    out = []
    for task in tasks:
        db.refresh(task)
        if task.course_id not in risks:
            risks[task.course_id] = risk_for(task.course)
        out.append(to_out(task, risks[task.course_id]))
    return out


@router.get("", response_model=list[TaskOut])
def list_tasks(
    show_done: bool = Query(False, description="Also include finished tasks"),
    course_id: int | None = Query(None, description="Only tasks of this course"),
    semester_id: int | None = Query(None, description="Tasks of this semester (default: your current one)"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Your tasks, highest priority first (ties go to the earlier deadline)."""
    query = select(Task).where(Task.user_id == user.id)
    if course_id is not None:
        query = query.where(Task.course_id == course_id)
    else:
        semester = semester_or_current(db, user, semester_id)
        query = query.join(Course, Task.course_id == Course.id).where(Course.semester_id == semester.id)
    if not show_done:
        query = query.where(Task.done.is_(False))

    risks: dict[int, tuple[float, str | None]] = {}  # worked out once per course
    out = []
    for task in db.scalars(query):
        if task.course_id not in risks:
            risks[task.course_id] = risk_for(task.course)
        out.append(to_out(task, risks[task.course_id]))
    out.sort(key=lambda t: (-t.priority, t.deadline))
    return out


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int,
    body: TaskUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    task = get_own_task(db, user, task_id)
    changes = body.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if value is None and field in NOT_NULL:
            raise HTTPException(422, f"'{field}' cannot be null.")
    if "course_id" in changes:
        get_own_course(db, user, changes["course_id"])

    # Entering a new score finishes the task, unless the request says otherwise.
    new_score = changes.get("score_percent")
    if new_score is not None and new_score != task.score_percent and "done" not in changes:
        changes["done"] = True

    for field, value in changes.items():
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return to_out(task, risk_for(task.course))


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.delete(get_own_task(db, user, task_id))
    db.commit()
