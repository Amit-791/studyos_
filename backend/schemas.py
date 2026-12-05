"""Shapes of the data that comes in and goes out of the API."""
import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from grading import GRADE_SCALE, MAX_POINTS


def check_password_rules(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    # bcrypt only reads the first 72 bytes, so longer passwords are refused
    # instead of being silently cut.
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 bytes long.")
    if value.isdigit() or value.isalpha():
        raise ValueError("Password must mix letters with numbers or symbols.")
    return value


USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9_.]{2,19}$")


def check_username(value: str) -> str:
    value = value.strip().lower()
    if not USERNAME_RE.match(value):
        raise ValueError("Username must be 3 to 20 characters: letters, numbers, dot or underscore.")
    return value


class SignupRequest(BaseModel):
    username: str
    password: str

    @field_validator("username")
    @classmethod
    def clean_username(cls, value: str) -> str:
        return check_username(value)

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return check_password_rules(value)


class PasswordRule(BaseModel):
    """Same password rules as signup, for choosing a new password."""

    password: str

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return check_password_rules(value)


class LoginRequest(BaseModel):
    username: str = Field(max_length=60)
    password: str = Field(max_length=200)

    @field_validator("username")
    @classmethod
    def lowercase_username(cls, value: str) -> str:
        return value.strip().lower()


class RecoverRequest(PasswordRule):
    username: str = Field(max_length=60)
    recovery_code: str = Field(min_length=8, max_length=60)

    @field_validator("username")
    @classmethod
    def lowercase_username(cls, value: str) -> str:
        return value.strip().lower()


class NewCodeRequest(BaseModel):
    password: str = Field(max_length=200)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    created_at: datetime
    has_recovery: bool = False


class SignupOut(UserOut):
    recovery_code: str


# ---------- small helpers ----------

def _clean_name(value: str, what: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError(f"{what} cannot be blank.")
    return value


def _blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip() or None


def _check_grade(value: str | None) -> str | None:
    if value is not None and value not in GRADE_SCALE:
        raise ValueError(f"Grade must be one of: {', '.join(GRADE_SCALE)}.")
    return value


# ---------- profile ----------

class ProfileOut(BaseModel):
    institute: str
    branch: str | None
    daily_hours: float = 4.0


class ProfileUpdate(BaseModel):
    """Send only what you want to change."""

    institute: str | None = Field(default=None, min_length=1, max_length=100)
    branch: str | None = Field(default=None, min_length=1, max_length=100)
    daily_hours: float | None = Field(default=None, ge=0.5, le=16, description="Hours per day you can study")

    @field_validator("institute", "branch")
    @classmethod
    def clean(cls, value: str | None) -> str | None:
        return None if value is None else _clean_name(value, "This field")


# ---------- semesters ----------

class SemesterCreate(BaseModel):
    number: int = Field(ge=1, le=12, description="Semester number, 1 to 12")
    label: str = Field(default="", max_length=50, description="For example: Autumn 2026")
    make_current: bool = False

    @field_validator("label")
    @classmethod
    def clean_label(cls, value: str) -> str:
        return value.strip()


class SemesterUpdate(BaseModel):
    number: int | None = Field(default=None, ge=1, le=12)
    label: str | None = Field(default=None, max_length=50)
    is_current: bool | None = None  # only true is accepted: make another semester current to move

    @field_validator("label")
    @classmethod
    def clean_label(cls, value: str | None) -> str | None:
        return None if value is None else value.strip()


class SemesterOut(BaseModel):
    id: int
    number: int
    label: str
    is_current: bool
    course_count: int
    total_credits: float


# ---------- courses ----------

class CourseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    credits: float = Field(gt=0, le=12, description="Course credits, for example 4")
    semester_id: int | None = Field(default=None, description="Leave out to use your current semester")
    code: str | None = Field(default=None, max_length=20, description="For example EE301")
    difficulty: int = Field(default=3, ge=1, le=5, description="1 = easy, 5 = very hard")
    hours_per_week: float | None = Field(default=None, ge=0, le=80, description="Study hours per week you plan")
    class_strength: int | None = Field(default=None, ge=1, le=5000, description="Students in the class")
    target_percent: float | None = Field(default=None, ge=0, le=100, description="Percent of the course you aim for")
    expected_grade: str | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return _clean_name(value, "Course name")

    @field_validator("code")
    @classmethod
    def clean_code(cls, value: str | None) -> str | None:
        return _blank_to_none(value)

    @field_validator("expected_grade")
    @classmethod
    def check_grade(cls, value: str | None) -> str | None:
        return _check_grade(value)


class CourseUpdate(BaseModel):
    """Send only what you want to change. code, hours_per_week, class_strength, target_percent and
    expected_grade can be set to null to clear them."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    credits: float | None = Field(default=None, gt=0, le=12)
    semester_id: int | None = None
    code: str | None = Field(default=None, max_length=20)
    difficulty: int | None = Field(default=None, ge=1, le=5)
    hours_per_week: float | None = Field(default=None, ge=0, le=80)
    class_strength: int | None = Field(default=None, ge=1, le=5000)
    target_percent: float | None = Field(default=None, ge=0, le=100)
    expected_grade: str | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        return None if value is None else _clean_name(value, "Course name")

    @field_validator("code")
    @classmethod
    def clean_code(cls, value: str | None) -> str | None:
        return _blank_to_none(value)

    @field_validator("expected_grade")
    @classmethod
    def check_grade(cls, value: str | None) -> str | None:
        return _check_grade(value)


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    semester_id: int
    name: str
    code: str | None
    credits: float
    difficulty: int
    hours_per_week: float | None
    class_strength: int | None
    target_percent: float | None
    expected_grade: str | None


class CourseStanding(BaseModel):
    course_id: int
    name: str
    credits: float
    earned: float
    graded_weight: float
    remaining_weight: float
    entered_weight: float
    current_average: float | None
    max_possible: float
    target_percent: float | None
    required_on_remaining: float | None
    status: Literal["secured", "reachable", "unreachable", "missed"] | None
    warning: str | None


# ---------- tasks ----------

TaskType = Literal["assignment", "quiz", "midsem", "endsem", "project", "lab", "other"]


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    course_id: int
    task_type: TaskType = "assignment"
    weightage: float = Field(ge=0, le=100, description="Percent of the course grade")
    deadline: date
    score_percent: float | None = Field(default=None, ge=0, le=100, description="Percent you scored, once graded")
    estimated_hours: float | None = Field(default=None, ge=0.5, le=200, description="Hours you think it needs")

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        return _clean_name(value, "Title")


class TaskBulkCreate(BaseModel):
    """Several tasks at once. Either all of them are saved or none."""

    tasks: list[TaskCreate] = Field(min_length=1, max_length=30)


class TaskUpdate(BaseModel):
    """Every field is optional: send only what you want to change."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    course_id: int | None = None
    task_type: TaskType | None = None
    weightage: float | None = Field(default=None, ge=0, le=100)
    deadline: date | None = None
    done: bool | None = None
    score_percent: float | None = Field(default=None, ge=0, le=100)  # null clears the score
    estimated_hours: float | None = Field(default=None, ge=0.5, le=200)  # null clears it

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        return None if value is None else _clean_name(value, "Title")


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    course_id: int
    course_name: str
    credits: float
    task_type: str
    weightage: float
    deadline: date
    done: bool
    score_percent: float | None
    estimated_hours: float | None
    priority: float  # worked out from weightage, credits, deadline and target, not stored
    risk_factor: float  # 1.0 unless the course has a target
    why: str  # plain-language reason for the priority


# ---------- CGPA ----------

class PreviousResults(BaseModel):
    cgpa: float = Field(ge=0, le=MAX_POINTS, description="CGPA before this semester")
    credits: float = Field(ge=0, le=1000, description="Credits completed before this semester")


class CgpaOut(BaseModel):
    prev_cgpa: float | None
    prev_credits: float | None
    graded_credits: float  # credits of the courses that have an expected grade
    total_credits: float  # credits of all your courses
    courses_missing_grade: int
    sgpa: float | None
    cgpa: float | None
    target_cgpa: float | None
    required_sgpa: float | None
    target_status: Literal["secured", "reachable", "unreachable"] | None
