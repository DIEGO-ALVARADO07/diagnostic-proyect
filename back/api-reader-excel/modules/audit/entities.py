"""Registro de eliminaciones permanentes.

Eliminar permanentemente borra la fila, y con ella su auditoría (quién la
desactivó y cuándo). Esta tabla guarda qué se borró, quién y cuándo. El nombre
de quien lo hizo se copia, porque esa cuenta también podría borrarse después.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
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
