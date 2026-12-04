"""Audit log (who did what), and the ``view_audit`` permission.

Upgrade creates ``audit_log``: one row per action (logins, password codes and
every change of data), with who did it (id, and a copy of the name and role),
the action and its module, what it was about, whether it worked, the detail
(changed fields, before and after) and the client IP and browser. It copies
the existing ``deletion_log`` rows as ``*.delete`` actions, so the history of
permanent deletions shows up too; ``deletion_log`` stays as it is. It also
adds the system permission ``view_audit`` (Sistema → Auditoría) and grants it
to the superadmin role, if the role exists.

Downgrade removes the permission and its grants, and drops the table.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019_audit_log"
down_revision: str | None = "0018_service_metrics"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

_PERMISSION = (
    "view_audit",
    "Ver la auditoría",
    "Quién hizo qué: inicios de sesión y cambios de datos (módulo técnico).",
)
_DELETIONS = {
    "account": ("user.delete", "users"),
    "role": ("role.delete", "roles"),
    "permission": ("permission.delete", "permissions"),
    "faculty": ("faculty.delete", "faculties"),
}
_INDEXES = (
    ("ix_audit_log_occurred_at", ["occurred_at"]),
    ("ix_audit_log_actor_user_id", ["actor_user_id"]),
    ("ix_audit_log_action", ["action"]),
    ("ix_audit_log_module", ["module"]),
)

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
_deletion_log = sa.table(
    "deletion_log",
    sa.column("entity_type", sa.String),
    sa.column("entity_id", sa.String),
    sa.column("label", sa.String),
    sa.column("deleted_by_user_id", sa.Integer),
    sa.column("deleted_by_name", sa.String),
    sa.column("deleted_at", sa.DateTime),
)
_audit_log = sa.table(
    "audit_log",
    sa.column("occurred_at", sa.DateTime),
    sa.column("actor_user_id", sa.Integer),
    sa.column("actor_name", sa.String),
    sa.column("action", sa.String),
    sa.column("module", sa.String),
    sa.column("target_type", sa.String),
    sa.column("target_id", sa.String),
    sa.column("target_label", sa.String),
    sa.column("success", sa.Boolean),
)


def upgrade() -> None:
    op.create_table(
        "audit_log",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("actor_name", sa.String(length=200), nullable=True),
        sa.Column("actor_role", sa.String(length=50), nullable=True),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("module", sa.String(length=20), nullable=False),
        sa.Column("target_type", sa.String(length=30), nullable=True),
        sa.Column("target_id", sa.String(length=64), nullable=True),
        sa.Column("target_label", sa.String(length=255), nullable=True),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("detail", sa.JSON(), nullable=True),
        sa.Column("ip", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=True),
        sa.ForeignKeyConstraint(
            ["actor_user_id"], ["api_users.id"], name="fk_audit_log_actor", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    for name, columns in _INDEXES:
        op.create_index(name, "audit_log", columns)

    connection = op.get_bind()
    deletions = connection.execute(
        sa.select(_deletion_log).order_by(_deletion_log.c.deleted_at)
    ).mappings().all()
    rows = [
        {
            "occurred_at": row["deleted_at"],
            "actor_user_id": row["deleted_by_user_id"],
            "actor_name": row["deleted_by_name"],
            "action": _DELETIONS[row["entity_type"]][0],
            "module": _DELETIONS[row["entity_type"]][1],
            "target_type": row["entity_type"],
            "target_id": row["entity_id"],
            "target_label": row["label"],
            "success": True,
        }
        for row in deletions
        if row["entity_type"] in _DELETIONS
    ]
    if rows:
        connection.execute(_audit_log.insert(), rows)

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
    for name, _ in reversed(_INDEXES):
        op.drop_index(name, table_name="audit_log")
    op.drop_table("audit_log")
