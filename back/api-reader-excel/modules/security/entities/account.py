"""Cuenta de usuario, su rol y su alcance.

- ``role`` es el código del rol (llave hacia ``roles.code``).
- **Alcance:** un decano ve los programas de sus facultades
  (``account_faculties``); un director de programa, los de sus programas
  (``account_programs``). Los demás roles no tienen alcance: ven todo lo que
  sus permisos les dejan.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.orm import Base, DeactivationMixin, utcnow
from modules.excel.entities.academic import AcademicProgram
from modules.faculties.entities import Faculty
from modules.security.entities.role import Role


class AccountFaculty(Base):
    __tablename__ = "account_faculties"

    account_id: Mapped[int] = mapped_column(
        ForeignKey("api_users.id", ondelete="CASCADE"), primary_key=True
    )
    faculty_id: Mapped[int] = mapped_column(
        ForeignKey(Faculty.id, ondelete="CASCADE"), primary_key=True
    )


class AccountProgram(Base):
    __tablename__ = "account_programs"

    account_id: Mapped[int] = mapped_column(
        ForeignKey("api_users.id", ondelete="CASCADE"), primary_key=True
    )
    program_id: Mapped[int] = mapped_column(
        ForeignKey(AcademicProgram.id, ondelete="CASCADE"), primary_key=True
    )


class Account(DeactivationMixin, Base):
    __tablename__ = "api_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        ForeignKey("roles.code", name="fk_api_users_role"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    role_record: Mapped[Role | None] = relationship(
        Role, lazy="joined", foreign_keys=[role]
    )
    faculty_links: Mapped[list[AccountFaculty]] = relationship(
        AccountFaculty, cascade="all, delete-orphan", order_by=AccountFaculty.faculty_id
    )
    program_links: Mapped[list[AccountProgram]] = relationship(
        AccountProgram, cascade="all, delete-orphan", order_by=AccountProgram.program_id
    )

    @property
    def role_name(self) -> str:
        return self.role_record.name if self.role_record is not None else self.role

    @property
    def faculty_ids(self) -> list[int]:
        return [link.faculty_id for link in self.faculty_links]

    @property
    def program_ids(self) -> list[int]:
        return [link.program_id for link in self.program_links]

    def set_scope(self, faculty_ids: list[int], program_ids: list[int]) -> None:
        # Se quitan solo los vínculos que sobran y se agregan los que faltan:
        # reemplazar la lista entera insertaría filas con la misma llave antes
        # de borrar las viejas.
        wanted_faculties = set(faculty_ids)
        self.faculty_links = [
            link for link in self.faculty_links if link.faculty_id in wanted_faculties
        ] + [
            AccountFaculty(faculty_id=i)
            for i in sorted(wanted_faculties - set(self.faculty_ids))
        ]
        wanted_programs = set(program_ids)
        self.program_links = [
            link for link in self.program_links if link.program_id in wanted_programs
        ] + [
            AccountProgram(program_id=i)
            for i in sorted(wanted_programs - set(self.program_ids))
        ]
