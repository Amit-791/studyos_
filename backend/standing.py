"""Where you stand in a course, and what you still need to reach your target.

Everything here is plain arithmetic on (weightage, score) pairs, so it is easy to test.

Terms (all "points" are out of the 100% of the course):
    earned     = sum of weightage x score / 100 over the tasks that have a score
    graded     = sum of weightage over the tasks that have a score
    remaining  = 100 - graded            (marks still to be won, including tasks not added yet)
"""
from typing import Iterable

EPS = 1e-9


def compute_standing(items: Iterable[tuple[float, float | None]], target: float | None) -> dict:
    """items are (weightage, score_percent or None) for every task in the course."""
    items = list(items)
    earned = sum(w * s / 100 for w, s in items if s is not None)
    graded = sum(w for w, s in items if s is not None)
    entered = sum(w for w, _ in items)
    remaining = max(100 - graded, 0.0)

    required = None
    status = None
    if target is not None:
        if earned + EPS >= target:
            status, required = "secured", 0.0
        elif remaining <= EPS:
            status = "missed"  # every mark is already graded and the target was not reached
        else:
            required = (target - earned) / remaining * 100
            status = "reachable" if required <= 100 + EPS else "unreachable"

    warning = None
    if entered > 100 + EPS:
        warning = f"The weightage of your tasks adds up to {entered:g}%, which is more than 100%."

    return {
        "earned": round(earned, 2),
        "graded_weight": round(graded, 2),
        "remaining_weight": round(remaining, 2),
        "entered_weight": round(entered, 2),
        "current_average": round(earned / graded * 100, 2) if graded > EPS else None,
        "max_possible": round(earned + remaining, 2),
        "target_percent": target,
        "required_on_remaining": None if required is None else round(required, 2),
        "status": status,
        "warning": warning,
    }


def risk_factor(standing: dict) -> float:
    """Multiplier for task priority, based on how hard the course target is to reach.

        no target              -> 1.0   (priority unchanged)
        target already secured -> 0.25  (more marks will not change the outcome)
        no marks left to win   -> 0.25
        otherwise              -> 0.5 + needed/100, kept between 0.5 and 1.5
                                  (needing 50% of what is left = 1.0, needing all of it = 1.5)
    """
    status = standing["status"]
    if status is None:
        return 1.0
    if status in ("secured", "missed"):
        return 0.25
    needed = standing["required_on_remaining"]
    return round(min(max(0.5 + needed / 100, 0.5), 1.5), 2)


def risk_note(standing: dict) -> str | None:
    """A short phrase for the 'why' line, or None when there is no target."""
    status = standing["status"]
    if status is None:
        return None
    if status == "secured":
        return "target already secured"
    if status == "missed":
        return "no marks left to gain"
    return f"needs {standing['required_on_remaining']:g}% on the rest"


def course_standing(course) -> dict:
    """Standing for an ORM Course (uses its tasks and its target)."""
    return compute_standing(
        ((t.weightage, t.score_percent) for t in course.tasks),
        course.target_percent,
    )
