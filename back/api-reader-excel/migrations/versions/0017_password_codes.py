"""Password change codes sent by email.

Upgrade creates ``password_codes``: one row per code (only its hash), with
its expiry, failed attempts and when it was used. Downgrade drops the table.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017_password_codes"
down_revision: str | None = "0016_scoped_students"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "password_codes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("used_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["api_users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_password_codes_user_id", "password_codes", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_password_codes_user_id", table_name="password_codes")
    op.drop_table("password_codes")
