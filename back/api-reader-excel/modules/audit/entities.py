"""Tablas de la auditoría.

- ``deletion_log``: qué se eliminó permanentemente, quién y cuándo (desde la
  reorganización de roles, paso 1b). Se sigue llenando.
- ``audit_log``: quién hizo qué (paso 5b). Una fila por acción: inicios de
  sesión, códigos de contraseña y todo lo que cambia datos.

El nombre y el rol de quien lo hizo se copian, porque esa cuenta podría
borrarse o cambiar de rol después.
"""

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from core.orm import Base, utcnow


class DeletionRecord(Base):
    __tablename__ = "deletion_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    """Qué se borró: ``account``, ``role``, ``permission``, ``faculty``…"""
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    """Nombre legible del registro borrado (usuario, nombre del rol…)."""
    deleted_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("api_users.id", ondelete="SET NULL"), nullable=True
    )
    deleted_by_name: Mapped[str] = mapped_column(String(200), nullable=False)
    deleted_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, index=True
    )


class AuditEvent(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, index=True
    )
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("api_users.id", ondelete="SET NULL", name="fk_audit_log_actor"),
        nullable=True,
        index=True,
    )
    actor_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    """Nombre de quien lo hizo; en un intento fallido, el usuario que se escribió."""
    actor_role: Mapped[str | None] = mapped_column(String(50), nullable=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    module: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    target_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    target_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    """``{"changes": [{"field", "before", "after"}], "info": [{"field", "value"}]}``."""
    ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
