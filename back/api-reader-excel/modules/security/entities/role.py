"""Roles y sus permisos: ``roles`` — ``role_permissions`` — ``permissions``.

- La cuenta guarda el **código** de su rol (``api_users.role``, llave hacia
  ``roles.code``).
- Los roles del sistema (``RoleCode``) los crea la migración. El superadmin
  puede crear más desde la interfaz, editarlos y desactivarlos.
- El **superadmin** tiene siempre todos los permisos y su rol no se
  desactiva ni se borra: así nadie se queda fuera del sistema.
- ``can_login = False`` (rol ``estudiante``): la cuenta existe, sirve para
  filtrar, pero no puede iniciar sesión.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.orm import Base, DeactivationMixin, utcnow
from modules.security.entities.permission import Permission


class RoleCode(StrEnum):
    SUPERADMIN = "superadmin"
    DIRECTIVO = "directivo"
    """Rector, vicerrector y otros directivos: solo lectura."""
    DIRECTOR_CURRICULO = "director_curriculo"
    """Antes ``instructor``: mismos permisos."""
    DECANO = "decano"
    """Solo lectura, limitado a los programas de sus facultades."""
    DIRECTOR_PROGRAMA = "director_programa"
    """Solo lectura, limitado a sus programas."""
    ESTUDIANTE = "estudiante"
    """Invitado: no inicia sesión."""


SCOPED_BY_FACULTY = RoleCode.DECANO
SCOPED_BY_PROGRAM = RoleCode.DIRECTOR_PROGRAMA


class RolePermission(Base):
    __tablename__ = "role_permissions"

    role_id: Mapped[int] = mapped_column(
        ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True
    )
    permission_id: Mapped[int] = mapped_column(
        ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True
    )


class Role(DeactivationMixin, Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    can_login: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    permissions: Mapped[list[Permission]] = relationship(
        Permission, secondary="role_permissions", order_by=Permission.code
    )

    @property
    def is_superadmin(self) -> bool:
        return self.code == RoleCode.SUPERADMIN
