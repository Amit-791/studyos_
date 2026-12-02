"""Grade letters and the SGPA / CGPA arithmetic.

The scale below is a common 10-point scale. If your college uses different letters or points,
change GRADE_SCALE and nothing else: the API and the screens read it from here.
"""

GRADE_SCALE: dict[str, int] = {
    "AA": 10,
    "AB": 9,
    "BB": 8,
    "BC": 7,
    "CC": 6,
    "CD": 5,
    "DD": 4,
    "F": 0,
}
MAX_POINTS = max(GRADE_SCALE.values())


def sgpa(entries: list[tuple[float, str]]) -> float | None:
    """SGPA from (credits, grade letter) pairs: credit-weighted average of grade points."""
    total_credits = sum(credits for credits, _ in entries)
    if total_credits == 0:
        return None
    points = sum(credits * GRADE_SCALE[grade] for credits, grade in entries)
    return points / total_credits


def combined_cgpa(prev_cgpa: float | None, prev_credits: float | None, sem_gpa: float, sem_credits: float) -> float:
    """CGPA after this semester, weighting each semester by its credits."""
    if not prev_credits or prev_cgpa is None:
        return sem_gpa
    return (prev_cgpa * prev_credits + sem_gpa * sem_credits) / (prev_credits + sem_credits)


def required_sgpa(target_cgpa: float, prev_cgpa: float | None, prev_credits: float | None, sem_credits: float) -> float:
    """The SGPA needed this semester to finish with target_cgpa. Can be below 0 (already safe)
    or above 10 (out of reach)."""
    if not prev_credits or prev_cgpa is None:
        return target_cgpa
    return (target_cgpa * (prev_credits + sem_credits) - prev_cgpa * prev_credits) / sem_credits
