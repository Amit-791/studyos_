"""The study plan: spreads the work over the days before each deadline.

How it works (a greedy, earliest-deadline-first schedule):
  * Every day, from today on, the student has `daily_hours` of study time.
  * Each day we put the tasks that are ready (not blocked by an unfinished prerequisite) into a heap
    ordered by earliest deadline, then highest priority, and give the most urgent task as many of
    the day's hours as it still needs, then the next one, until the day is full.
  * A task still unfinished at the end of its deadline day is "late": we report how many hours are missing.

This file does not touch the database, so the what-if simulator can call it with changed inputs.
"""
import heapq
from dataclasses import dataclass, field
from datetime import date, timedelta

# Typical hours for each kind of task, before the course difficulty is applied.
BASE_HOURS = {"assignment": 4, "quiz": 3, "midsem": 10, "endsem": 14, "project": 12, "lab": 3, "other": 2}
# difficulty 1..5 -> multiplier
DIFFICULTY_FACTOR = {1: 0.7, 2: 0.85, 3: 1.0, 4: 1.2, 5: 1.4}

STEP = 0.5  # hours are handed out in half-hour pieces
CRUNCH_SHARE = 0.85  # a week this full (or fuller) is called a crunch week
MAX_DAYS = 180


def default_hours(task_type: str, difficulty: int) -> float:
    hours = BASE_HOURS.get(task_type, 2) * DIFFICULTY_FACTOR.get(difficulty, 1.0)
    return max(STEP, round(hours / STEP) * STEP)


@dataclass
class PlanTask:
    id: int
    title: str
    course_name: str
    deadline: date
    hours: float
    priority: float = 0.0
    prereqs: set[int] = field(default_factory=set)  # ids of unfinished tasks that must be done first
    earliest_start: date | None = None  # used by the what-if simulator


def build_plan(tasks: list[PlanTask], today: date, daily_hours: float, horizon_days: int = 28) -> dict:
    by_id = {t.id: t for t in tasks}
    remaining = {t.id: t.hours for t in tasks}
    finished_on: dict[int, date] = {}
    blocks: dict[date, list[dict]] = {}
    first_seen: dict[int, date] = {}

    # An overdue task is planned from today on, and flagged as overdue.
    eff_deadline = {t.id: max(t.deadline, today) for t in tasks}
    last_day = min(max([eff_deadline[t.id] for t in tasks], default=today), today + timedelta(days=MAX_DAYS))

    day = today
    while day <= last_day:
        capacity = daily_hours
        heap = []
        for t in tasks:
            if remaining[t.id] <= 0 or day > eff_deadline[t.id]:
                continue
            if t.earliest_start and day < t.earliest_start:
                continue
            # prerequisites must be finished on an EARLIER day (and prerequisites outside the plan count as done)
            if any(p in by_id and (p not in finished_on or finished_on[p] >= day) for p in t.prereqs):
                continue
            heapq.heappush(heap, (eff_deadline[t.id], -t.priority, t.id))

        while heap and capacity >= STEP:
            _, _, tid = heapq.heappop(heap)
            give = min(remaining[tid], capacity)
            give = max(STEP, round(give / STEP) * STEP) if give >= STEP else give
            give = min(give, remaining[tid], capacity)
            if give <= 0:
                continue
            remaining[tid] = round(remaining[tid] - give, 4)
            capacity = round(capacity - give, 4)
            t = by_id[tid]
            blocks.setdefault(day, []).append(
                {"task_id": tid, "title": t.title, "course_name": t.course_name, "hours": give, "deadline": t.deadline}
            )
            first_seen.setdefault(tid, day)
            if remaining[tid] <= 1e-9:
                remaining[tid] = 0
                finished_on[tid] = day
        day += timedelta(days=1)

    # ---- result ----
    horizon_end = today + timedelta(days=horizon_days - 1)
    days_out = []
    d = today
    while d <= min(horizon_end, max([*blocks.keys(), today])):
        items = blocks.get(d, [])
        days_out.append({"date": d, "total_hours": round(sum(b["hours"] for b in items), 2), "blocks": items})
        d += timedelta(days=1)

    late = []
    for t in tasks:
        if remaining[t.id] > 0:
            # never got a single hour while it had a prerequisite: it was waiting for that task
            blocked = t.id not in first_seen and any(p in by_id for p in t.prereqs)
            late.append(
                {
                    "task_id": t.id,
                    "title": t.title,
                    "course_name": t.course_name,
                    "deadline": t.deadline,
                    "overdue": t.deadline < today,
                    "short_hours": round(remaining[t.id], 2),
                    "blocked_by_prerequisite": blocked,
                }
            )
    late.sort(key=lambda x: (x["deadline"], x["task_id"]))

    # weeks (Monday to Sunday) that are nearly full
    weeks = {}
    for d_, items in blocks.items():
        monday = d_ - timedelta(days=d_.weekday())
        weeks[monday] = weeks.get(monday, 0) + sum(b["hours"] for b in items)
    week_capacity = daily_hours * 7
    weeks_out = [
        {
            "week_start": monday,
            "scheduled_hours": round(hours, 2),
            "capacity_hours": round(week_capacity, 2),
            "load_percent": round(100 * hours / week_capacity) if week_capacity else 0,
            "crunch": hours >= CRUNCH_SHARE * week_capacity,
        }
        for monday, hours in sorted(weeks.items())
    ]

    total_needed = round(sum(t.hours for t in tasks), 2)
    total_short = round(sum(x["short_hours"] for x in late), 2)
    warnings = []
    if late:
        warnings.append(
            f"Overloaded: {len(late)} task{'s' if len(late) != 1 else ''} cannot be finished in time with "
            f"{daily_hours:g} hours a day ({total_short:g} hours short). Add study hours, or move or drop something."
        )
    crunch = [w for w in weeks_out if w["crunch"]]
    if crunch:
        warnings.append(
            f"Crunch week{'s' if len(crunch) != 1 else ''}: the week{'s' if len(crunch) != 1 else ''} of "
            + ", ".join(w["week_start"].strftime("%d %b") for w in crunch[:4])
            + " ha" + ("ve" if len(crunch) != 1 else "s") + " almost no free time. Start earlier if you can."
        )

    return {
        "days": days_out,
        "late": late,
        "weeks": weeks_out,
        "warnings": warnings,
        "total_hours_needed": total_needed,
        "total_hours_short": total_short,
        "finish_dates": {tid: d for tid, d in finished_on.items()},
    }
