"""The ``view_participation`` permission (Participación).

Upgrade adds the system permission ``view_participation`` (the Participación
module: per program, how many had to take each test and how many did) and
grants it to the superadmin, directivo and director_curriculo roles, if they
exist. It creates no table: the module reads the same data as Progreso por
programa.

Downgrade removes the permission and its grants.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020_view_participation"
down_revision: str | None = "0019_audit_log"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

_PERMISSION = (
    "view_participation",
    "Ver participación",
    "Participación por programa en ESE y CORHUILA: debían presentar, presentaron y faltan.",
)
_ROLES = ("superadmin", "directivo", "director_curriculo")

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


def _permission_id(connection) -> int | None:
    return connection.execute(
        sa.select(_permissions.c.id).where(_permissions.c.code == _PERMISSION[0])
    ).scalar()


def upgrade() -> None:
    connection = op.get_bind()
    if _permission_id(connection) is None:
        now = connection.execute(sa.select(sa.func.current_timestamp())).scalar()
        code, name, description = _PERMISSION
        connection.execute(
            _permissions.insert().values(
                code=code, name=name, description=description, is_system=True,
                is_active=True, created_at=now, updated_at=now,
            )
        )
    permission_id = _permission_id(connection)
    role_ids = connection.execute(
        sa.select(_roles.c.id).where(_roles.c.code.in_(_ROLES))
    ).scalars().all()
    for role_id in role_ids:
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
    permission_id = _permission_id(connection)
    if permission_id is not None:
        connection.execute(
            _role_permissions.delete().where(_role_permissions.c.permission_id == permission_id)
        )
        connection.execute(_permissions.delete().where(_permissions.c.id == permission_id))
