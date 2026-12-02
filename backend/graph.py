"""Task dependencies ('B can only start after A is finished'), the dependency graph, and the what-if simulator."""
from collections import deque
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import get_current_user
from courses import semester_or_current
from database import get_db
from models import Course, Task, TaskDependency, User
from plan import plan_inputs, resolve_today
from planner import build_plan
from tasks import get_own_task

router = APIRouter(prefix="/graph", tags=["graph"])


class DependencyCreate(BaseModel):
    task_id: int = Field(description="The task that has to wait")
    depends_on_id: int = Field(description="The task that must be finished first")


def _prereq_map(db: Session, user: User) -> dict[int, set[int]]:
    result: dict[int, set[int]] = {}
    for dep in db.scalars(select(TaskDependency).where(TaskDependency.user_id == user.id)):
        result.setdefault(dep.task_id, set()).add(dep.depends_on_id)
    return result


def would_make_a_cycle(prereqs: dict[int, set[int]], task_id: int, depends_on_id: int) -> bool:
    """Adding 'task depends on depends_on' makes a loop if depends_on already (directly or not) waits for task."""
    seen, stack = set(), [depends_on_id]
    while stack:
        node = stack.pop()
        if node == task_id:
            return True
        if node in seen:
            continue
        seen.add(node)
        stack.extend(prereqs.get(node, ()))
    return False


def levels(node_ids: set[int], prereqs: dict[int, set[int]]) -> dict[int, int]:
    """Topological layers (Kahn's algorithm): level 0 has no prerequisites, level 1 waits only for level 0, ..."""
    inside = {n: {p for p in prereqs.get(n, ()) if p in node_ids} for n in node_ids}
    dependents: dict[int, list[int]] = {n: [] for n in node_ids}
    for n, ps in inside.items():
        for p in ps:
            dependents[p].append(n)
    waiting = {n: len(ps) for n, ps in inside.items()}
    level = {n: 0 for n in node_ids}
    queue = deque(sorted(n for n, w in waiting.items() if w == 0))
    while queue:
        n = queue.popleft()
        for m in dependents[n]:
            level[m] = max(level[m], level[n] + 1)
            waiting[m] -= 1
            if waiting[m] == 0:
                queue.append(m)
    return level


@router.post("/deps", status_code=status.HTTP_201_CREATED)
def add_dependency(body: DependencyCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if body.task_id == body.depends_on_id:
        raise HTTPException(422, "A task cannot depend on itself.")
    get_own_task(db, user, body.task_id)
    get_own_task(db, user, body.depends_on_id)
    prereqs = _prereq_map(db, user)
    if body.depends_on_id in prereqs.get(body.task_id, set()):
        raise HTTPException(status.HTTP_409_CONFLICT, "That dependency already exists.")
    if would_make_a_cycle(prereqs, body.task_id, body.depends_on_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "That would make a loop: the other task already waits for this one.")
    dep = TaskDependency(user_id=user.id, task_id=body.task_id, depends_on_id=body.depends_on_id)
    db.add(dep)
    db.commit()
    return {"id": dep.id, "task_id": dep.task_id, "depends_on_id": dep.depends_on_id}


@router.delete("/deps/{dep_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_dependency(dep_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    dep = db.scalar(select(TaskDependency).where(TaskDependency.id == dep_id, TaskDependency.user_id == user.id))
    if dep is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dependency not found.")
    db.delete(dep)
    db.commit()


@router.get("")
def get_graph(
    semester_id: int | None = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Tasks of a semester as a graph: each task with its layer, what it waits for, and whether it is blocked."""
    semester = semester_or_current(db, user, semester_id)
    tasks = db.scalars(
        select(Task)
        .join(Course, Task.course_id == Course.id)
        .where(Task.user_id == user.id, Course.semester_id == semester.id)
    ).all()
    ids = {t.id for t in tasks}
    done = {t.id for t in tasks if t.done}

    deps = [
        d
        for d in db.scalars(select(TaskDependency).where(TaskDependency.user_id == user.id))
        if d.task_id in ids and d.depends_on_id in ids
    ]
    prereqs: dict[int, set[int]] = {}
    for d in deps:
        prereqs.setdefault(d.task_id, set()).add(d.depends_on_id)
    layer = levels(ids, prereqs)

    nodes = []
    for t in sorted(tasks, key=lambda t: (layer[t.id], t.deadline, t.id)):
        waiting_for = sorted(p for p in prereqs.get(t.id, ()) if p not in done)
        nodes.append(
            {
                "id": t.id,
                "title": t.title,
                "course_name": t.course.name,
                "deadline": t.deadline,
                "done": t.done,
                "level": layer[t.id],
                "blocked": bool(waiting_for) and not t.done,
                "waiting_for": waiting_for,
            }
        )
    return {
        "nodes": nodes,
        "edges": [{"id": d.id, "task_id": d.task_id, "depends_on_id": d.depends_on_id} for d in deps],
    }


class WhatIf(BaseModel):
    task_id: int
    delay_days: int = Field(ge=1, le=60, description="How many days you put this task off")
    semester_id: int | None = None
    today: date | None = None


def _descendants(prereqs: dict[int, set[int]], root: int) -> set[int]:
    """Every task that directly or indirectly waits for `root`."""
    dependents: dict[int, set[int]] = {}
    for task, ps in prereqs.items():
        for p in ps:
            dependents.setdefault(p, set()).add(task)
    seen, stack = set(), [root]
    while stack:
        for nxt in dependents.get(stack.pop(), ()):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return seen


@router.post("/whatif")
def what_if(body: WhatIf, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """'What if I put this task off by N days?' Plans twice, with and without the delay, and compares."""
    today = resolve_today(body.today)
    get_own_task(db, user, body.task_id)
    base_tasks = plan_inputs(db, user, body.semester_id, today)
    target = next((t for t in base_tasks if t.id == body.task_id), None)
    if target is None:
        raise HTTPException(422, "That task is finished or is not in this semester, so there is nothing to delay.")

    baseline = build_plan(base_tasks, today, user.daily_hours)
    delayed_tasks = plan_inputs(db, user, body.semester_id, today)
    for t in delayed_tasks:
        if t.id == body.task_id:
            t.earliest_start = today + timedelta(days=body.delay_days)
    scenario = build_plan(delayed_tasks, today, user.daily_hours)

    names = {t.id: t for t in base_tasks}
    base_late = {x["task_id"] for x in baseline["late"]}
    newly_late = [x for x in scenario["late"] if x["task_id"] not in base_late]

    base_finish, new_finish = baseline["finish_dates"], scenario["finish_dates"]
    moved = []
    for tid, new_day in new_finish.items():
        old_day = base_finish.get(tid)
        if old_day and new_day > old_day:
            moved.append(
                {"task_id": tid, "title": names[tid].title, "finishes": new_day, "was": old_day, "days_later": (new_day - old_day).days}
            )
    moved.sort(key=lambda m: (-m["days_later"], m["task_id"]))

    downstream = _descendants(_prereq_map(db, user), body.task_id) & set(names)
    if newly_late:
        verdict = (
            f"Putting '{target.title}' off by {body.delay_days} day{'s' if body.delay_days != 1 else ''} makes "
            f"{len(newly_late)} task{'s' if len(newly_late) != 1 else ''} miss {'its' if len(newly_late) == 1 else 'their'} deadline: "
            + ", ".join(f"'{x['title']}'" for x in newly_late[:5])
            + "."
        )
    elif moved:
        verdict = (
            f"You can afford the delay: nothing becomes late, but {len(moved)} task"
            f"{'s' if len(moved) != 1 else ''} finish later."
        )
    else:
        verdict = f"No effect: delaying '{target.title}' by {body.delay_days} days changes nothing in your plan."

    return {
        "verdict": verdict,
        "delayed_task": {"id": target.id, "title": target.title},
        "delay_days": body.delay_days,
        "newly_late": newly_late,
        "finish_later": moved,
        "downstream_task_ids": sorted(downstream),
        "baseline_late_count": len(baseline["late"]),
        "scenario_late_count": len(scenario["late"]),
        "baseline_hours_short": baseline["total_hours_short"],
        "scenario_hours_short": scenario["total_hours_short"],
    }
