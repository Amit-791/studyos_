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


def test_existing_accounts_get_a_username_from_their_email(tmp_path):
    """Upgrading from the e-mail version: every account keeps its data and gets a unique username."""
    from alembic import command
    from sqlalchemy import text

    import db_migrate

    url = f"sqlite:///{tmp_path}/legacy.db"
    cfg = db_migrate.alembic_config(url)
    command.upgrade(cfg, "31d2b1b958ad")
    engine = create_engine(url)
    with engine.begin() as conn:
        for email in ["b25ee1006@iitj.ac.in", "Amit+Test@example.com", "a@x.com", "amit@one.com", "amit@two.com"]:
            conn.execute(
                text("INSERT INTO users (email, password_hash, created_at, institute, email_verified, daily_hours) VALUES (:e, 'x', '2026-12-01', 'IIT Jodhpur', 0, 4)"),
                {"e": email},
            )
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        names = [r[0] for r in conn.execute(text("SELECT username FROM users ORDER BY id"))]
    engine.dispose()
    assert names == ["b25ee1006", "amit_test", "a_user", "amit", "amit2"]
