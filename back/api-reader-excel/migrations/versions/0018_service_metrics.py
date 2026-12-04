"""API consumption per hour, and the ``view_system`` permission.

Upgrade creates ``service_metrics``: one row per hour, route template, method
and role, with request and error counts, total and max time, bytes sent and a
time histogram (``le_100`` … ``gt_5000`` ms). It also adds the system
permission ``view_system`` (Sistema → Consumo de servicios and Estado del
sistema) and grants it to the superadmin role, if the role exists.

Downgrade removes the permission and its grants, and drops the table.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018_service_metrics"
down_revision: str | None = "0017_password_codes"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

_PERMISSION = (
    "view_system",
    "Ver el sistema",
    "Consumo de los servicios y estado del servidor (módulos técnicos).",
)
_BUCKETS = ("le_100", "le_250", "le_500", "le_1000", "le_2000", "le_5000", "gt_5000")

_roles = sa.table("roles", sa.column("id", sa.Integer), sa.column("code", sa.String))
_permissions = sa.table(
    "permissions",
    sa.column("id", sa.Integer),
    sa.column("code", sa.String),
    sa.column("name", sa.String),
    sa.column("description", sa.String),
    sa.column("is_system", sa.Boolean),
    sa.column("is_active", sa.Boolean),
    sa.column("created_at", sa.DateTime),
    sa.column("updated_at", sa.DateTime),
)
_role_permissions = sa.table(
    "role_permissions",
    sa.column("role_id", sa.Integer),
    sa.column("permission_id", sa.Integer),
)


def upgrade() -> None:
    op.create_table(
        "service_metrics",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("hour", sa.DateTime(), nullable=False),
        sa.Column("service", sa.String(length=40), nullable=False),
        sa.Column("method", sa.String(length=8), nullable=False),
        sa.Column("route", sa.String(length=200), nullable=False),
        sa.Column("role", sa.String(length=50), nullable=False),
        sa.Column("requests", sa.Integer(), nullable=False),
        sa.Column("client_errors", sa.Integer(), nullable=False),
        sa.Column("server_errors", sa.Integer(), nullable=False),
        sa.Column("total_ms", sa.Float(), nullable=False),
        sa.Column("max_ms", sa.Float(), nullable=False),
        sa.Column("bytes_sent", sa.BigInteger(), nullable=False),
        *(sa.Column(name, sa.Integer(), nullable=False) for name in _BUCKETS),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hour", "method", "route", "role", name="uq_service_metrics_key"),
    )
    op.create_index("ix_service_metrics_hour", "service_metrics", ["hour"])

    connection = op.get_bind()
    exists = connection.execute(
        sa.select(_permissions.c.id).where(_permissions.c.code == _PERMISSION[0])
    ).scalar()
    if exists is None:
        now = connection.execute(sa.select(sa.func.current_timestamp())).scalar()
        code, name, description = _PERMISSION
        connection.execute(
            _permissions.insert().values(
                code=code, name=name, description=description, is_system=True,
                is_active=True, created_at=now, updated_at=now,
            )
        )
    permission_id = connection.execute(
        sa.select(_permissions.c.id).where(_permissions.c.code == _PERMISSION[0])
    ).scalar()
    role_id = connection.execute(
        sa.select(_roles.c.id).where(_roles.c.code == "superadmin")
    ).scalar()
    if role_id is not None and permission_id is not None:
        granted = connection.execute(
            sa.select(_role_permissions.c.role_id).where(
                _role_permissions.c.role_id == role_id,
                _role_permissions.c.permission_id == permission_id,
            )
        ).first()
        if granted is None:
            connection.execute(
                _role_permissions.insert().values(role_id=role_id, permission_id=permission_id)
            )


def downgrade() -> None:
    connection = op.get_bind()
    permission_id = connection.execute(
        sa.select(_permissions.c.id).where(_permissions.c.code == _PERMISSION[0])
    ).scalar()
    if permission_id is not None:
        connection.execute(
            _role_permissions.delete().where(_role_permissions.c.permission_id == permission_id)
        )
        connection.execute(_permissions.delete().where(_permissions.c.id == permission_id))
    op.drop_index("ix_service_metrics_hour", table_name="service_metrics")
    op.drop_table("service_metrics")
