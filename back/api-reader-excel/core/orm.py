"""Base declarativa compartida por todos los modelos ORM de la aplicación.

Todos los módulos (security, excel, …) registran sus tablas en esta misma
metadata, que es la que versiona Alembic en ``migrations/``.
"""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column


def utcnow() -> datetime:
    """Fecha y hora UTC sin zona horaria (las columnas DateTime son naive)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class DeactivationMixin:
    """Eliminar es desactivar: el registro queda con quién y cuándo lo hizo.

    Solo el superadmin ve los desactivados, y desde ahí los reactiva o los
    elimina permanentemente.
    """

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    @declared_attr
    def deactivated_by_user_id(cls) -> Mapped[int | None]:
        # ``roles`` y ``api_users`` se apuntan entre sí (la cuenta a su rol, el
        # rol a quien lo desactivó): esa llave se crea después de las tablas.
        return mapped_column(
            ForeignKey(
                "api_users.id",
                ondelete="SET NULL",
                name=f"fk_{cls.__tablename__}_deactivated_by",
                use_alter=cls.__tablename__ == "roles",
            ),
            nullable=True,
        )

    def deactivate(self, actor_id: int | None) -> None:
        self.is_active = False
        self.deactivated_at = utcnow()
        self.deactivated_by_user_id = actor_id

    def reactivate(self) -> None:
        self.is_active = True
        self.deactivated_at = None
        self.deactivated_by_user_id = None
