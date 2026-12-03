"""Códigos para cambiar la contraseña, enviados al correo registrado.

Nadie cambia su contraseña desde la aplicación sin uno de estos códigos (el
superadmin sí puede ponérsela a otra cuenta, como respaldo). Solo se guarda el
hash del código, nunca el código.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from core.orm import Base, utcnow


class PasswordCode(Base):
    __tablename__ = "password_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("api_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    """Intentos fallidos; al llegar al máximo el código ya no sirve."""
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    """Cuando se usó o se reemplazó por uno nuevo."""
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
