from sqlalchemy import func, select
from sqlalchemy.orm import Session

from modules.excel.entities.academic import AcademicProgram
from modules.faculties.entities import Faculty, FacultyProgram
from modules.security.entities.account import AccountFaculty


class FacultyRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, faculty_id: int) -> Faculty | None:
        return self.db.get(Faculty, faculty_id)

    def get_by_name(self, name: str) -> Faculty | None:
        return self.db.scalar(
            select(Faculty).where(func.lower(Faculty.name) == name.casefold())
        )

    def get_many(self, faculty_ids: list[int]) -> list[Faculty]:
        if not faculty_ids:
            return []
        return list(self.db.scalars(select(Faculty).where(Faculty.id.in_(faculty_ids))))

    def list(self, active: bool) -> list[Faculty]:
        return list(
            self.db.scalars(
                select(Faculty).where(Faculty.is_active.is_(active)).order_by(Faculty.name)
            )
        )

    def count_accounts(self, faculty_id: int) -> int:
        """Cuentas (decanos) vinculadas a la facultad."""
        return (
            self.db.scalar(
                select(func.count())
                .select_from(AccountFaculty)
                .where(AccountFaculty.faculty_id == faculty_id)
            )
            or 0
        )

    def programs_in_other_faculties(
        self, program_ids: list[int], faculty_id: int | None
    ) -> list[tuple[str, str]]:
        """(programa, facultad) de los programas que ya están en otra facultad."""
        if not program_ids:
            return []
        statement = (
            select(AcademicProgram.canonical_name, Faculty.name)
            .join(FacultyProgram, FacultyProgram.program_id == AcademicProgram.id)
            .join(Faculty, Faculty.id == FacultyProgram.faculty_id)
            .where(AcademicProgram.id.in_(program_ids))
        )
        if faculty_id is not None:
            statement = statement.where(Faculty.id != faculty_id)
        return [(program, faculty) for program, faculty in self.db.execute(statement)]

    def add(self, faculty: Faculty) -> None:
        self.db.add(faculty)

    def delete(self, faculty: Faculty) -> None:
        self.db.delete(faculty)


class ProgramRepository:
    """Programas académicos, para validar los que se asignan a mano."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_many(self, program_ids: list[int]) -> list[AcademicProgram]:
        if not program_ids:
            return []
        return list(
            self.db.scalars(
                select(AcademicProgram).where(AcademicProgram.id.in_(program_ids))
            )
        )

    def names(self, program_ids: list[int]) -> dict[int, str]:
        return {program.id: program.canonical_name for program in self.get_many(program_ids)}
