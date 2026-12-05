"""login by username (no email) with a recovery code

Revision ID: 5c7a91e2b3d4
Revises: 31d2b1b958ad
Create Date: 2026-12-05
"""
import re

import sqlalchemy as sa
from alembic import op

revision = "5c7a91e2b3d4"
down_revision = "31d2b1b958ad"
branch_labels = None
depends_on = None


def _username_from(email, taken):
    """Existing accounts keep working: their username is the part of the email before the @."""
    local = (email or "user").split("@")[0].lower()
    base = re.sub(r"[^a-z0-9_.]", "_", local).strip("._")[:20] or "user"
    if len(base) < 3:
        base = (base + "_user")[:20]
    name, n = base, 1
    while name in taken:
        n += 1
        suffix = str(n)
        name = base[: 20 - len(suffix)] + suffix
    taken.add(name)
    return name


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("username", sa.String(length=20), nullable=True))
        batch.add_column(sa.Column("recovery_hash", sa.String(length=64), nullable=True))
        batch.alter_column("email", existing_type=sa.String(length=254), nullable=True)

    conn = op.get_bind()
    taken: set[str] = set()
    for user_id, email in conn.execute(sa.text("SELECT id, email FROM users ORDER BY id")).fetchall():
        conn.execute(
            sa.text("UPDATE users SET username = :u WHERE id = :i"),
            {"u": _username_from(email, taken), "i": user_id},
        )

    with op.batch_alter_table("users") as batch:
        batch.alter_column("username", existing_type=sa.String(length=20), nullable=False)
        batch.create_index("ix_users_username", ["username"], unique=True)


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(sa.text("UPDATE users SET email = username || '@local.invalid' WHERE email IS NULL"))
    with op.batch_alter_table("users") as batch:
        batch.drop_index("ix_users_username")
        batch.alter_column("email", existing_type=sa.String(length=254), nullable=False)
        batch.drop_column("recovery_hash")
        batch.drop_column("username")
