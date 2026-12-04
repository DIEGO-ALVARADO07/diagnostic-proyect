"""Decano and director de programa get ``view_participation``.

Participación only shows them their programs: the API limits the rows to the
programs of the dean's faculties, or to the director's programs (same scope
as Trazabilidad), and the total is the total of those programs.

Upgrade adds the grant to each role, if the role and the permission exist and
the grant is missing (the superadmin may have changed the roles from the UI).
Downgrade removes those two grants.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0021_scoped_participation"
down_revision: str | None = "0020_view_participation"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

_PERMISSION = "view_participation"
_ROLES = ("decano", "director_programa")

_roles = sa.table("roles", sa.column("id", sa.Integer), sa.column("code", sa.String))
_permissions = sa.table(
    "permissions", sa.column("id", sa.Integer), sa.column("code", sa.String)
)
_role_permissions = sa.table(
    "role_permissions",
    sa.column("role_id", sa.Integer),
    sa.column("permission_id", sa.Integer),
)


def _ids(connection) -> tuple[int | None, dict[str, int]]:
    permission_id = connection.execute(
        sa.select(_permissions.c.id).where(_permissions.c.code == _PERMISSION)
    ).scalar()
    role_ids = dict(
        connection.execute(
            sa.select(_roles.c.code, _roles.c.id).where(_roles.c.code.in_(_ROLES))
        ).all()
    )
    return permission_id, role_ids


def upgrade() -> None:
    connection = op.get_bind()
    permission_id, role_ids = _ids(connection)
    if permission_id is None:
        return
    for role_id in role_ids.values():
        granted = connection.execute(
            sa.select(_role_permissions.c.role_id).where(
                _role_permissions.c.role_id == role_id,
                _role_permissions.c.permission_id == permission_id,
            )
        ).first()
        if granted is None:
            connection.execute(
                _role_permissions.insert().values(
                    role_id=role_id, permission_id=permission_id
                )
            )


def downgrade() -> None:
    connection = op.get_bind()
    permission_id, role_ids = _ids(connection)
    if permission_id is None or not role_ids:
        return
    connection.execute(
        _role_permissions.delete().where(
            _role_permissions.c.permission_id == permission_id,
            _role_permissions.c.role_id.in_(list(role_ids.values())),
        )
    )
