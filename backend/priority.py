"""How a task's priority is worked out. One place, so the formula is easy to change and explain."""
from datetime import date


def days_left(deadline: date, today: date | None = None) -> int:
    """Days until the deadline. Due today or overdue counts as 1, so we never divide by zero
    and urgent tasks stay at the top of the list."""
    today = today or date.today()
    return max((deadline - today).days, 1)


def impact(weightage: float, credits: float) -> float:
    """How much this task can move your CGPA. CGPA is weighted by credits, so the same
    weightage matters more in a 4-credit course than in a 2-credit one."""
    return weightage * credits


def priority_score(
    weightage: float,
    credits: float,
    deadline: date,
    today: date | None = None,
    factor: float = 1.0,
) -> float:
    """impact x risk factor, per day left. A higher score means "do this first".

    `factor` comes from the course target (see standing.risk_factor) and is 1.0 without a target.

    Examples:
        30% midsem, 4 credits, 3 days left  -> 30 x 4 / 3  = 40.0
        5% quiz,    2 credits, 1 day left   ->  5 x 2 / 1  = 10.0
        40% project, 3 credits, 30 days     -> 40 x 3 / 30 =  4.0
    """
    return round(impact(weightage, credits) * factor / days_left(deadline, today), 2)


def explain(
    weightage: float,
    credits: float,
    deadline: date,
    today: date | None = None,
    note: str | None = None,
    factor: float = 1.0,
) -> str:
    """A plain sentence showing where the score came from."""
    days = days_left(deadline, today)
    today = today or date.today()
    if deadline <= today:
        when = "due today or overdue"
    else:
        when = f"{days} day{'s' if days != 1 else ''} left"
    text = f"{weightage:g}% of grade x {credits:g} credits, {when}"
    if note:
        text += f", {note} (x{factor:g})"
    return text
