import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from database import Base
from db_migrate import run_migrations


def test_migrations_build_exactly_the_tables_in_models_py(tmp_path):
    url = f"sqlite:///{tmp_path}/fresh.db"
    run_migrations(url)
    engine = create_engine(url)
    with engine.connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection, opts={"compare_type": True}), Base.metadata)
    engine.dispose()
    # If this fails, models.py changed without a migration. Run:  alembic revision --autogenerate -m "what changed"
    assert differences == []


def test_running_the_migrations_twice_is_safe(tmp_path):
    url = f"sqlite:///{tmp_path}/twice.db"
    run_migrations(url)
    run_migrations(url)
    engine = create_engine(url)
    assert {"users", "semesters", "courses", "tasks", "alembic_version"} <= set(inspect(engine).get_table_names())
    engine.dispose()


def test_an_old_database_without_migrations_gets_a_clear_message(tmp_path):
    url = f"sqlite:///{tmp_path}/old.db"
    engine = create_engine(url)
    Base.metadata.create_all(bind=engine)   # how the earlier versions made their tables
    engine.dispose()
    with pytest.raises(RuntimeError, match="older version"):
        run_migrations(url)
