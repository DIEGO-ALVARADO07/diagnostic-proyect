from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    inspect,
)
from sqlalchemy.engine import Engine

_SECURITY_TABLES = {"api_users", "api_access_tokens"}
_ACADEMIC_TABLES = {
    "excel_imports",
    "academic_students",
    "academic_programs",
    "academic_program_aliases",
    "academic_results",
    "td_programas_reference",
    "excel_dashboard_state",
}


def _security_metadata() -> MetaData:
    """Las tablas de seguridad tal como las crea ``0001_security_tables``.

    Una base sin historial de Alembic es de antes de las migraciones: se
    compara con ese esquema inicial, no con los modelos de hoy (que ya tienen
    más columnas y la llave hacia ``roles``).
    """
    metadata = MetaData()
    Table(
        "api_users",
        metadata,
        Column("id", Integer, primary_key=True, autoincrement=True),
        Column("username", String(80), unique=True, nullable=False),
        Column("email", String(255), unique=True, nullable=False),
        Column("full_name", String(200), nullable=False),
        Column("password_hash", String(255), nullable=False),
        Column("role", String(20), nullable=False),
        Column("is_active", Boolean, nullable=False),
        Column("created_at", DateTime, nullable=False),
        Column("updated_at", DateTime, nullable=False),
        Index("ix_api_users_role", "role"),
    )
    Table(
        "api_access_tokens",
        metadata,
        Column("id", Integer, primary_key=True, autoincrement=True),
        Column(
            "user_id",
            Integer,
            ForeignKey("api_users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        Column("token_hash", String(64), unique=True, nullable=False),
        Column("expires_at", DateTime, nullable=False, index=True),
        Column("revoked", Boolean, nullable=False),
        Column("created_at", DateTime, nullable=False),
    )
    return metadata


def _include_security_tables(
    name: str | None, object_type: str, parent_names: dict[str, str]
) -> bool:
    if object_type == "schema":
        return name is None
    if object_type == "table":
        return name in _SECURITY_TABLES
    return parent_names.get("table_name") in _SECURITY_TABLES


class DatabaseMigrationService:
    def __init__(self, config: Config, engine: Engine) -> None:
        self.config = config
        self.engine = engine

    def upgrade(self) -> None:
        with self.engine.connect() as connection:
            tables = set(inspect(connection).get_table_names())

            existing_security_tables = tables & _SECURITY_TABLES
            if "alembic_version" not in tables and existing_security_tables:
                if existing_security_tables != _SECURITY_TABLES:
                    raise RuntimeError(
                        "El esquema de seguridad está incompleto; revisa la base antes "
                        "de aplicar migraciones."
                    )
                if tables & _ACADEMIC_TABLES:
                    raise RuntimeError(
                        "El esquema académico existe sin historial Alembic; "
                        "verifica la base antes de aplicar migraciones."
                    )

                differences = compare_metadata(
                    MigrationContext.configure(
                        connection,
                        opts={"include_name": _include_security_tables},
                    ),
                    _security_metadata(),
                )
                if differences:
                    raise RuntimeError(
                        "El esquema existente no coincide con los modelos de seguridad; "
                        "no se aplicó ni marcó ninguna migración."
                    )

        if "alembic_version" not in tables and existing_security_tables:
            command.stamp(self.config, "0001_security_tables")
        command.upgrade(self.config, "head")
