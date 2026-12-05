"""Database tables."""
from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Accounts are identified by a username. The old email column is kept (empty for new accounts).
    username: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    email: Mapped[str | None] = mapped_column(String(254), unique=True, index=True, nullable=True)
    # We store only the bcrypt hash, never the password itself.
    password_hash: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    # Which college and branch the student is in (branch stays empty until they fill it in).
    institute: Mapped[str] = mapped_column(String(100), default="IIT Jodhpur")
    branch: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # CGPA and credits from earlier semesters (empty until the user enters them).
    prev_cgpa: Mapped[float | None] = mapped_column(Float, nullable=True)
    prev_credits: Mapped[float | None] = mapped_column(Float, nullable=True)
    # SHA-256 of the recovery code that can reset the password (we never store the code itself).
    recovery_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # No longer used (kept so older databases stay valid).
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # When the password last changed. Login tokens issued before this stop working.
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Hours per day the student can study, used by the study plan.
    daily_hours: Mapped[float] = mapped_column(Float, default=4.0, server_default="4")

    @property
    def has_recovery(self) -> bool:
        return bool(self.recovery_hash)


class Semester(Base):
    """One semester of the student. Exactly one of a user's semesters is the current one."""

    __tablename__ = "semesters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(Integer)  # 1 to 12
    label: Mapped[str] = mapped_column(String(50), default="")  # for example "Autumn 2026"
    is_current: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    # Deleting a semester deletes its courses (and their tasks).
    courses: Mapped[list["Course"]] = relationship(back_populates="semester", cascade="all, delete-orphan")


class Course(Base):
    """A course in one semester. Credits are entered once here, not on every task."""

    __tablename__ = "courses"
    __table_args__ = (UniqueConstraint("semester_id", "name", name="uq_course_semester_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    semester_id: Mapped[int] = mapped_column(ForeignKey("semesters.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    code: Mapped[str | None] = mapped_column(String(20), nullable=True)  # for example "EE301"
    credits: Mapped[float] = mapped_column(Float)
    # How hard the student finds the course (1 easy to 5 very hard) and the study hours per week
    # they think it needs. The study plan will use both.
    difficulty: Mapped[int] = mapped_column(Integer, default=3)
    hours_per_week: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Number of students in the class, as typed by the student.
    class_strength: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Percent of the whole course the user wants to finish with (optional).
    target_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Grade letter the user expects, used by the CGPA predictor (optional).
    expected_grade: Mapped[str | None] = mapped_column(String(2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    semester: Mapped["Semester"] = relationship(back_populates="courses")
    # Deleting a course deletes its tasks too.
    tasks: Mapped[list["Task"]] = relationship(back_populates="course", cascade="all, delete-orphan")


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Every task belongs to one user, so each account only ever sees its own tasks.
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    task_type: Mapped[str] = mapped_column(String(20), default="assignment")
    # Percent of the course grade this task is worth (0 to 100). Drives the priority.
    weightage: Mapped[float] = mapped_column(Float, default=0.0)
    deadline: Mapped[date] = mapped_column(Date)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    # Percent the user scored on this task, once it is graded (empty until then).
    score_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Hours the student thinks this task needs. Empty means "use a default for this kind of task".
    estimated_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    course: Mapped["Course"] = relationship(back_populates="tasks")


class AuthToken(Base):
    """A one-time link token for verifying an email or resetting a password. Only a hash is stored."""

    __tablename__ = "auth_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10))  # "verify" or "reset"
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TaskDependency(Base):
    """'task_id can only start after depends_on_id is finished'."""

    __tablename__ = "task_dependencies"
    __table_args__ = (UniqueConstraint("task_id", "depends_on_id", name="uq_task_dependency"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    depends_on_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)


class StudyLog(Base):
    """Time the student actually studied, so it can be compared with the plan."""

    __tablename__ = "study_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True)
    day: Mapped[date] = mapped_column(Date)
    minutes: Mapped[int] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SharedTask(Base):
    """A task a student shares by code, so classmates can add the same deadline to their own list."""

    __tablename__ = "shared_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    task_type: Mapped[str] = mapped_column(String(20))
    weightage: Mapped[float] = mapped_column(Float)
    deadline: Mapped[date] = mapped_column(Date)
    course_name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
