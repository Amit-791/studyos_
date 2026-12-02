"""Alembic environment: tells Alembic which tables the app has and which database to change."""
from alembic import context
from sqlalchemy import create_engine

import models  # noqa: F401  (registers the tables on Base.metadata)
from database import DATABASE_URL
from database import Base

config = context.config
target_metadata = Base.metadata


def _url() -> str:
    # db_migrate.py passes the address in; running the alembic command by hand uses DATABASE_URL.
    return config.get_main_option("sqlalchemy.url") or DATABASE_URL


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(_url())
    with engine.connect() as connection:
        # render_as_batch lets SQLite change tables the way other databases do.
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
