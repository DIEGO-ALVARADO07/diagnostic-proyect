"""Qué programas puede consultar una cuenta.

- **Decano:** los programas de sus facultades activas.
- **Director de programa:** los programas que tiene asignados.
- **Los demás roles:** todos (``None``).

Un decano sin facultades, o con facultades sin programas, no ve ninguno: el
conjunto queda vacío, no ``None``.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.faculties.entities import Faculty, FacultyProgram
from modules.security.entities import Account
from modules.security.entities.role import SCOPED_BY_FACULTY, SCOPED_BY_PROGRAM


def program_scope(db: Session, account: Account) -> frozenset[str] | None:
    """Ids de programa (como texto, igual que en los resultados) o ``None`` = todos."""
    if account.role == SCOPED_BY_PROGRAM:
        return frozenset(str(program_id) for program_id in account.program_ids)
    if account.role == SCOPED_BY_FACULTY:
        if not account.faculty_ids:
            return frozenset()
        program_ids = db.scalars(
            select(FacultyProgram.program_id)
            .join(Faculty, Faculty.id == FacultyProgram.faculty_id)
            .where(
                FacultyProgram.faculty_id.in_(account.faculty_ids),
                Faculty.is_active.is_(True),
            )
        )
        return frozenset(str(program_id) for program_id in program_ids)
    return None
