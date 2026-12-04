"""Facultades (solo superadmin).

Reglas:
- El nombre no se repite (sin importar mayúsculas).
- Un programa está en una sola facultad: si ya está en otra, se avisa en vez
  de moverlo sin que nadie lo note.
- Eliminar permanentemente solo se puede sobre una facultad desactivada y sin
  decanos vinculados. Sus programas quedan sin facultad. Queda en el registro
  de eliminaciones.
- Cada cambio queda en la auditoría; al editar, con los programas que se
  agregaron y quitaron.
"""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.exceptions import ConflictError, InvalidDataError, NotFoundError
from modules.audit.recorder import Detail, changes, detail, info, record_event
from modules.audit.repository import record_permanent_deletion
from modules.faculties.dtos import (
    FacultyCreateRequest,
    FacultyProgramItem,
    FacultyResponse,
    FacultyUpdateRequest,
)
from modules.faculties.entities import Faculty
from modules.faculties.repository import FacultyRepository, ProgramRepository
from modules.security.entities import Account

FACULTY_NOT_FOUND = "Facultad no encontrada."


class FacultyService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.faculties = FacultyRepository(db)
        self.programs = ProgramRepository(db)

    def list_faculties(self, active: bool) -> list[FacultyResponse]:
        return [self._response(faculty) for faculty in self.faculties.list(active)]

    def create_faculty(self, payload: FacultyCreateRequest, actor: Account) -> FacultyResponse:
        self._check_name(payload.name, None)
        self._check_programs(payload.program_ids, None)
        faculty = Faculty(name=payload.name, created_by_user_id=actor.id)
        faculty.set_programs(payload.program_ids)
        self.faculties.add(faculty)
        self._commit("faculty.create", actor, faculty, detail(facts=info({
            "Programas": list(self.programs.names(faculty.program_ids).values()),
        })))
        return self._response(faculty)

    def update_faculty(
        self, faculty_id: int, payload: FacultyUpdateRequest, actor: Account
    ) -> FacultyResponse:
        faculty = self._faculty(faculty_id)
        before_name, before_programs = faculty.name, set(faculty.program_ids)
        if payload.name is not None:
            self._check_name(payload.name, faculty.id)
            faculty.name = payload.name
        if payload.program_ids is not None:
            self._check_programs(payload.program_ids, faculty.id)
            faculty.set_programs(payload.program_ids)
        after_programs = set(faculty.program_ids)
        names = self.programs.names(list(before_programs | after_programs))
        self._commit("faculty.update", actor, faculty, detail(
            changes({"Nombre": (before_name, faculty.name)}),
            info({
                "Programas agregados": sorted(
                    names.get(i, str(i)) for i in after_programs - before_programs
                ) or None,
                "Programas quitados": sorted(
                    names.get(i, str(i)) for i in before_programs - after_programs
                ) or None,
            }),
        ))
        return self._response(faculty)

    def deactivate_faculty(self, faculty_id: int, actor: Account) -> None:
        faculty = self._faculty(faculty_id)
        if not faculty.is_active:
            raise ConflictError("La facultad ya está desactivada.")
        faculty.deactivate(actor.id)
        self._commit("faculty.deactivate", actor, faculty)

    def reactivate_faculty(self, faculty_id: int, actor: Account) -> FacultyResponse:
        faculty = self._faculty(faculty_id)
        if faculty.is_active:
            raise ConflictError("La facultad ya está activa.")
        faculty.reactivate()
        self._commit("faculty.reactivate", actor, faculty)
        return self._response(faculty)

    def delete_faculty_permanently(self, faculty_id: int, actor: Account) -> None:
        faculty = self._faculty(faculty_id)
        if faculty.is_active:
            raise ConflictError("Primero hay que desactivar la facultad.")
        deans = self.faculties.count_accounts(faculty.id)
        if deans:
            raise ConflictError(
                f"Esta facultad tiene {deans} decano(s) vinculado(s); cámbialos primero."
            )
        record_permanent_deletion(self.db, "faculty", faculty.id, faculty.name, actor)
        self.faculties.delete(faculty)
        self._commit()

    # --- Ayudas ------------------------------------------------------------

    def _faculty(self, faculty_id: int) -> Faculty:
        faculty = self.faculties.get(faculty_id)
        if faculty is None:
            raise NotFoundError(FACULTY_NOT_FOUND)
        return faculty

    def _check_name(self, name: str, faculty_id: int | None) -> None:
        existing = self.faculties.get_by_name(name)
        if existing is not None and existing.id != faculty_id:
            raise ConflictError(f"Ya existe la facultad «{existing.name}».")

    def _check_programs(self, program_ids: list[int], faculty_id: int | None) -> None:
        wanted = set(program_ids)
        if len(self.programs.get_many(list(wanted))) != len(wanted):
            raise InvalidDataError("Algún programa no existe.")
        taken = self.faculties.programs_in_other_faculties(list(wanted), faculty_id)
        if taken:
            listed = "; ".join(f"{program} ({faculty})" for program, faculty in taken)
            raise ConflictError(
                f"Estos programas ya están en otra facultad: {listed}. Quítalos de allá primero."
            )

    def _response(self, faculty: Faculty) -> FacultyResponse:
        names = self.programs.names(faculty.program_ids)
        return FacultyResponse(
            id=faculty.id,
            name=faculty.name,
            is_active=faculty.is_active,
            deactivated_at=faculty.deactivated_at,
            programs=[
                FacultyProgramItem(id=program_id, name=names.get(program_id, ""))
                for program_id in faculty.program_ids
            ],
            account_count=self.faculties.count_accounts(faculty.id),
        )

    def _commit(
        self,
        audit_action: str | None = None,
        actor: Account | None = None,
        faculty: Faculty | None = None,
        audit_detail: Detail | None = None,
    ) -> None:
        """Guarda; con ``audit_action``, también la acción en la auditoría."""
        try:
            if audit_action is not None and faculty is not None:
                self.db.flush()
                record_event(
                    self.db, audit_action, actor,
                    target_type="faculty", target_id=faculty.id, target_label=faculty.name,
                    detail=audit_detail,
                )
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("Ya existe un registro con esos datos.") from None
