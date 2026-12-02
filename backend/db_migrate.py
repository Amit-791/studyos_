"""Runs the database migrations (Alembic) when the app starts, so the tables always match models.py."""
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from database import DATABASE_URL

BASE_DIR = Path(__file__).resolve().parent


def alembic_config(url: str = DATABASE_URL) -> Config:
    config = Config(str(BASE_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BASE_DIR / "migrations"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))  # % must be doubled in .ini values
    return config


def run_migrations(url: str = DATABASE_URL) -> None:
    engine = create_engine(url)
    try:
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    if tables and "alembic_version" not in tables:
        raise RuntimeError(
            "This database was created by an older version of StudyOS, before migrations existed. "
            "If it only holds test data, delete it (for SQLite: backend/studyos.db) and start again."
        )
    command.upgrade(alembic_config(url), "head")
