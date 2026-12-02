"""Facultades y sus programas.

Los archivos no traen la facultad de un programa, así que el superadmin crea
las facultades y les asigna programas. Un programa está en una sola facultad
(``faculty_programs.program_id`` es la llave). Un decano ve los programas de
sus facultades.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.orm import Base, DeactivationMixin, utcnow
from modules.excel.entities.academic import AcademicProgram


class FacultyProgram(Base):
    __tablename__ = "faculty_programs"

    program_id: Mapped[int] = mapped_column(
        ForeignKey(AcademicProgram.id, ondelete="CASCADE"), primary_key=True
    )
    faculty_id: Mapped[int] = mapped_column(
        ForeignKey("faculties.id", ondelete="CASCADE"), nullable=False, index=True
    )


class Faculty(DeactivationMixin, Base):
    __tablename__ = "faculties"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    created_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("api_users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    program_links: Mapped[list[FacultyProgram]] = relationship(
        FacultyProgram, cascade="all, delete-orphan", order_by=FacultyProgram.program_id
    )

    @property
    def program_ids(self) -> list[int]:
        return [link.program_id for link in self.program_links]

    def set_programs(self, program_ids: list[int]) -> None:
        # Igual que en las cuentas: se quitan los que sobran y se agregan los
        # que faltan, para no insertar una llave repetida.
        wanted = set(program_ids)
        self.program_links = [
            link for link in self.program_links if link.program_id in wanted
        ] + [
            FacultyProgram(program_id=i)
            for i in sorted(wanted - set(self.program_ids))
        ]
