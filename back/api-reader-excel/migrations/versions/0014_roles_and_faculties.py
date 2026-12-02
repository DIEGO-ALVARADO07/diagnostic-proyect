"""Roles and permissions in the database, faculties, account scope and deletion log.

Upgrade:
1. ``roles``, ``permissions`` and ``role_permissions``, filled with the system
   roles and permissions (a copy of ``modules/security/catalog.py`` as of this
   migration).
2. ``api_users``: ``instructor`` becomes ``director_curriculo`` (same
   permissions, new name). ``role`` becomes a foreign key to ``roles.code``.
   Adds ``deactivated_at`` and ``deactivated_by_user_id``. ``estudiante``
   accounts stay: that role exists but cannot log in.
3. ``faculties`` and ``faculty_programs`` (a program belongs to one faculty).
4. ``account_faculties`` (decanos) and ``account_programs`` (directores de
   programa).
5. ``deletion_log``: what was deleted permanently, by whom and when.

Downgrade drops all of it. ``director_curriculo`` goes back to ``instructor``,
and accounts with roles that did not exist before (directivo, decano,
director de programa, or roles created in the UI) become ``estudiante``.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014_roles_and_faculties"
down_revision: str | None = "0013_enrollment_matching"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

_PERMISSIONS: tuple[tuple[str, str, str], ...] = (
    ("view_results", "Ver resultados", "Dashboard, ESE y CORHUILA."),
    ("view_programs", "Ver programas", "Módulo Programas."),
    ("view_students", "Ver estudiantes", "Módulo Estudiantes."),
    ("view_courses", "Ver cursos", "Cursos por nivel y sus estudiantes."),
    ("manage_courses", "Gestionar cursos", "Crear, inscribir estudiantes y eliminar cursos."),
    ("upload_excel", "Importar Excel", "Subir los archivos de ESE y CORHUILA."),
    (
        "manage_corhuila_programs",
        "Asignar programas en CORHUILA",
        "Asignar a mano el programa de un estudiante y recalcular el cruce.",
    ),
    ("view_history", "Ver histórico", "Excel cargados y cuál está activo."),
    ("manage_imports", "Gestionar importaciones", "Ver todas las importaciones y desactivarlas."),
    ("manage_enrollment", "Gestionar matriculados", "Subir y consultar el archivo de matriculados."),
    ("read_users", "Ver usuarios", "Listado de cuentas."),
    ("update_users", "Editar usuarios", "Cambiar nombre y correo de otras cuentas."),
    ("create_users", "Crear usuarios", "Crear cuentas."),
    ("delete_users", "Eliminar usuarios", "Desactivar cuentas."),
    ("manage_roles", "Gestionar roles y permisos", "Crear, editar y desactivar roles y permisos."),
    ("manage_faculties", "Gestionar facultades", "Crear facultades y asignarles programas."),
    ("read_own_profile", "Ver mi perfil", "Consultar los datos propios."),
    ("update_own_profile", "Editar mi perfil", "Cambiar nombre, correo y contraseña propios."),
)

_PROFILE = ("read_own_profile", "update_own_profile")
_ROLES: tuple[tuple[str, str, str, bool, tuple[str, ...]], ...] = (
    (
        "superadmin", "Super administrador", "Administra todo el sistema.", True,
        tuple(code for code, _name, _description in _PERMISSIONS),
    ),
    (
        "directivo", "Directivo", "Rector, vicerrector y otros directivos. Solo lectura.", True,
        ("view_results", "view_programs", "view_students", "view_courses", "view_history", *_PROFILE),
    ),
    (
        "director_curriculo", "Director de currículo",
        "Antes instructor: importa Excel y gestiona cursos.", True,
        (
            "view_results", "view_programs", "view_students", "view_courses",
            "manage_courses", "upload_excel", "manage_corhuila_programs",
            "view_history", "read_users", "update_users", *_PROFILE,
        ),
    ),
    ("decano", "Decano", "Solo lectura de los programas de sus facultades.", True, _PROFILE),
    ("director_programa", "Director de programa", "Solo lectura de sus programas.", True, _PROFILE),
    ("estudiante", "Estudiante", "Invitado: no inicia sesión.", False, ()),
)

_ROLE_FK = "fk_api_users_role"
_USER_DEACTIVATED_FK = "fk_api_users_deactivated_by"


def _deactivation_columns(table: str) -> list[sa.SchemaItem]:
    return [
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("deactivated_at", sa.DateTime(), nullable=True),
        sa.Column("deactivated_by_user_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["deactivated_by_user_id"], ["api_users.id"], ondelete="SET NULL",
            name=f"fk_{table}_deactivated_by",
        ),
    ]


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "permissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("is_system", sa.Boolean(), nullable=False),
        *_timestamps(),
        *_deactivation_columns("permissions"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("can_login", sa.Boolean(), nullable=False),
        sa.Column("is_system", sa.Boolean(), nullable=False),
        *_timestamps(),
        *_deactivation_columns("roles"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.Column("permission_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["permission_id"], ["permissions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("role_id", "permission_id"),
    )
    _seed_catalog()

    connection = op.get_bind()
    connection.execute(
        sa.text("UPDATE api_users SET role = 'director_curriculo' WHERE role = 'instructor'")
    )
    known = {code for code, *_rest in _ROLES}
    unknown = {
        row[0] for row in connection.execute(sa.text("SELECT DISTINCT role FROM api_users"))
    } - known
    if unknown:
        raise RuntimeError(
            f"Hay cuentas con roles desconocidos: {sorted(unknown)}. Corrígelas antes de migrar."
        )

    with op.batch_alter_table("api_users") as batch:
        batch.alter_column(
            "role", existing_type=sa.String(length=20), type_=sa.String(length=30),
            existing_nullable=False,
        )
        batch.add_column(sa.Column("deactivated_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("deactivated_by_user_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(_ROLE_FK, "roles", ["role"], ["code"])
        batch.create_foreign_key(
            _USER_DEACTIVATED_FK, "api_users", ["deactivated_by_user_id"], ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "faculties",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        *_deactivation_columns("faculties"),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["api_users.id"], ondelete="SET NULL",
            name="fk_faculties_created_by",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "faculty_programs",
        sa.Column("program_id", sa.Integer(), nullable=False),
        sa.Column("faculty_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["program_id"], ["academic_programs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["faculty_id"], ["faculties.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("program_id"),
    )
    op.create_index("ix_faculty_programs_faculty_id", "faculty_programs", ["faculty_id"])
    op.create_table(
        "account_faculties",
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("faculty_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["api_users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["faculty_id"], ["faculties.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("account_id", "faculty_id"),
    )
    op.create_table(
        "account_programs",
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("program_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["api_users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["program_id"], ["academic_programs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("account_id", "program_id"),
    )
    op.create_table(
        "deletion_log",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=255), nullable=False),
        sa.Column("deleted_by_user_id", sa.Integer(), nullable=True),
        sa.Column("deleted_by_name", sa.String(length=200), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["deleted_by_user_id"], ["api_users.id"], ondelete="SET NULL",
            name="fk_deletion_log_deleted_by",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_deletion_log_deleted_at", "deletion_log", ["deleted_at"])


def _seed_catalog() -> None:
    connection = op.get_bind()
    now = connection.execute(sa.select(sa.func.current_timestamp())).scalar()
    permissions = sa.table(
        "permissions",
        sa.column("code", sa.String), sa.column("name", sa.String),
        sa.column("description", sa.String), sa.column("is_system", sa.Boolean),
        sa.column("is_active", sa.Boolean), sa.column("created_at", sa.DateTime),
        sa.column("updated_at", sa.DateTime), sa.column("id", sa.Integer),
    )
    roles = sa.table(
        "roles",
        sa.column("code", sa.String), sa.column("name", sa.String),
        sa.column("description", sa.String), sa.column("can_login", sa.Boolean),
        sa.column("is_system", sa.Boolean), sa.column("is_active", sa.Boolean),
        sa.column("created_at", sa.DateTime), sa.column("updated_at", sa.DateTime),
        sa.column("id", sa.Integer),
    )
    role_permissions = sa.table(
        "role_permissions", sa.column("role_id", sa.Integer), sa.column("permission_id", sa.Integer)
    )
    op.bulk_insert(permissions, [
        {
            "code": code, "name": name, "description": description, "is_system": True,
            "is_active": True, "created_at": now, "updated_at": now,
        }
        for code, name, description in _PERMISSIONS
    ])
    op.bulk_insert(roles, [
        {
            "code": code, "name": name, "description": description, "can_login": can_login,
            "is_system": True, "is_active": True, "created_at": now, "updated_at": now,
        }
        for code, name, description, can_login, _granted in _ROLES
    ])
    permission_ids = dict(connection.execute(sa.select(permissions.c.code, permissions.c.id)).all())
    role_ids = dict(connection.execute(sa.select(roles.c.code, roles.c.id)).all())
    rows = [
        {"role_id": role_ids[code], "permission_id": permission_ids[permission]}
        for code, _name, _description, _can_login, granted in _ROLES
        for permission in granted
    ]
    if rows:
        op.bulk_insert(role_permissions, rows)


def downgrade() -> None:
    op.drop_index("ix_deletion_log_deleted_at", table_name="deletion_log")
    op.drop_table("deletion_log")
    op.drop_table("account_programs")
    op.drop_table("account_faculties")
    op.drop_index("ix_faculty_programs_faculty_id", table_name="faculty_programs")
    op.drop_table("faculty_programs")
    op.drop_table("faculties")

    with op.batch_alter_table("api_users") as batch:
        batch.drop_constraint(_USER_DEACTIVATED_FK, type_="foreignkey")
        batch.drop_constraint(_ROLE_FK, type_="foreignkey")
        batch.drop_column("deactivated_by_user_id")
        batch.drop_column("deactivated_at")
    connection = op.get_bind()
    connection.execute(
        sa.text("UPDATE api_users SET role = 'instructor' WHERE role = 'director_curriculo'")
    )
    connection.execute(
        sa.text(
            "UPDATE api_users SET role = 'estudiante' "
            "WHERE role NOT IN ('superadmin', 'instructor', 'estudiante')"
        )
    )
    with op.batch_alter_table("api_users") as batch:
        batch.alter_column(
            "role", existing_type=sa.String(length=30), type_=sa.String(length=20),
            existing_nullable=False,
        )

    op.drop_table("role_permissions")
    op.drop_table("roles")
    op.drop_table("permissions")
