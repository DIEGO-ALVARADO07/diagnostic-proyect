"""Punto de entrada del dashboard: compone los servicios y comparte la caché.

``DashboardService`` mantiene la interfaz que usan las rutas y las pruebas y
delega cada caso de uso:

- ``DashboardImportService``: importar, listar y desactivar importaciones.
- ``DashboardQueryService``: overview, programa, estudiante e importación activa.
- ``DashboardCompareService``: ESE frente a CORHUILA en un periodo.
- ``StudentLevelsService``: todos los estudiantes de los Excel por nivel.

Ambos comparten el mismo ``DashboardDatasetLoader`` (y su caché), de modo que una
importación recién cargada queda disponible para las consultas y una
desactivación libera su entrada.
"""

from http import HTTPStatus

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.exceptions import ApplicationError
from modules.audit.recorder import changes, detail, info, record_event
from modules.excel.entities.academic import AcademicProgram, AcademicStudent
from modules.excel.services.dashboard_compare_service import DashboardCompareService
from modules.excel.services.student_levels_service import StudentLevelsService
from modules.excel.services.program_resolution import (
    ProgramAssignmentError,
    assign_student_program,
    refresh_corhuila_programs,
    students_without_program,
)

from modules.excel.dtos.requests.dashboard import DashboardFilterQuery
from modules.excel.dtos.requests.read_workbook import ReadWorkbookRequest
from modules.excel.dtos.responses.dashboard import (
    CorhuilaResolveResponse,
    DashboardCompareResponse,
    ProgramCatalogResponse,
    ProgramOptionResponse,
    DashboardImportListResponse,
    DashboardImportResponse,
    DashboardImportRestoreResponse,
    DashboardOverviewResponse,
    DashboardProgramResponse,
    DashboardResultsResponse,
    DashboardStudentResponse,
    StudentLevelsResponse,
)
from modules.excel.entities.assessment import Source
from modules.excel.repositories.dashboard_persistence_repository import (
    DashboardPersistenceRepository,
)
from modules.excel.repositories.dashboard_repository import (
    DashboardWorkbookRepository,
)
from modules.excel.services.dashboard_cache import DashboardDatasetCache
from modules.excel.services.dashboard_dataset_loader import DashboardDatasetLoader
from modules.excel.services.participation_service import ParticipationService
from modules.excel.services.program_progress_service import ProgramProgressService
from modules.excel.services.student_trace_service import StudentTraceService
from modules.excel.services.dashboard_import_service import DashboardImportService
from modules.excel.services.dashboard_processor import DashboardProcessor
from modules.excel.services.dashboard_query_service import (
    MAX_PAGE_SIZE,
    DashboardQueryService,
)
from modules.excel.services.excel_service import ExcelService
from modules.security.entities import Account

__all__ = ["MAX_PAGE_SIZE", "DashboardService"]


class DashboardService:
    def __init__(
        self,
        repository: DashboardWorkbookRepository | None = None,
        processor: DashboardProcessor | None = None,
        persistence: DashboardPersistenceRepository | None = None,
        excel_service: ExcelService | None = None,
        dataset_cache: DashboardDatasetCache | None = None,
    ) -> None:
        persistence = persistence or DashboardPersistenceRepository()
        self.loader = DashboardDatasetLoader(dataset_cache)
        self.queries = DashboardQueryService(persistence, self.loader)
        self.imports = DashboardImportService(
            repository=repository or DashboardWorkbookRepository(),
            processor=processor or DashboardProcessor(),
            persistence=persistence,
            excel_service=excel_service or ExcelService(),
            loader=self.loader,
            queries=self.queries,
        )
        self.comparison = DashboardCompareService(persistence, self.loader)
        self.student_levels = StudentLevelsService(persistence, self.loader)
        self.progress = ProgramProgressService(persistence, self.loader)
        self.student_trace = StudentTraceService(self.progress)
        self.participation = ParticipationService(self.progress)

    @property
    def dataset_cache(self) -> DashboardDatasetCache:
        return self.loader.cache

    # --- Dashboard principal y revisión de CORHUILA ----------------------------

    def compare(
        self,
        db: Session,
        moment: int | None = None,
        program_id: str | None = None,
        period: str | None = None,
        scope: frozenset[str] | None = None,
    ) -> DashboardCompareResponse:
        return self.comparison.compare(db, moment, program_id, period, scope)

    def list_students(
        self,
        db: Session,
        level: str | None = None,
        program_id: str | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 50,
        period: str | None = None,
        scope: frozenset[str] | None = None,
    ) -> StudentLevelsResponse:
        return self.student_levels.list(
            db, level, program_id, search, page, page_size, period, scope
        )

    def program_catalog(self, db: Session) -> ProgramCatalogResponse:
        return ProgramCatalogResponse(
            programs=[
                ProgramOptionResponse(program_id=str(program.id), name=program.canonical_name)
                for program in db.scalars(
                    select(AcademicProgram)
                    .where(AcademicProgram.is_active.is_(True))
                    .order_by(AcademicProgram.canonical_name)
                )
            ]
        )

    def assign_student_program(
        self,
        db: Session,
        student_id: int,
        program_id: int | None,
        account: Account,
    ) -> CorhuilaResolveResponse:
        """Programa manual de un estudiante "por revisar"; se guarda y se aplica."""
        student = db.get(AcademicStudent, student_id)
        before = student.assigned_program_id if student is not None else None
        try:
            changed = assign_student_program(db, student_id, program_id, account.id)
        except ProgramAssignmentError as error:
            db.rollback()
            raise ApplicationError(HTTPStatus.NOT_FOUND, str(error)) from None
        name = " ".join(part for part in (student.first_name, student.last_name) if part)
        record_event(
            db, "import.assign_program", account,
            target_type="student", target_id=student_id,
            target_label=name or f"Estudiante {student_id}",
            detail=detail(
                changes({"Programa asignado": (
                    _program_name(db, before), _program_name(db, program_id)
                )}),
                info({"Filas de CORHUILA que cambiaron": changed}),
            ),
        )
        db.commit()
        # Las filas de CORHUILA cambiaron de programa: los datasets en caché no.
        self.loader.cache.clear()
        return CorhuilaResolveResponse(
            changed_rows=changed,
            without_program=len(students_without_program(db)),
        )

    def resolve_corhuila(self, db: Session, account: Account) -> CorhuilaResolveResponse:
        """Vuelve a cruzar todas las filas de CORHUILA con el histórico de ESE."""
        changed = refresh_corhuila_programs(db)
        record_event(
            db, "import.resolve_corhuila", account,
            detail=detail(facts=info({"Filas que cambiaron de programa": changed})),
        )
        db.commit()
        self.loader.cache.clear()
        return CorhuilaResolveResponse(
            changed_rows=changed,
            without_program=len(students_without_program(db)),
        )

    # --- Escritura ------------------------------------------------------------

    def validate_upload(self, filename: str) -> str:
        return self.imports.validate_upload(filename)

    def import_workbook(
        self,
        request: ReadWorkbookRequest,
        account: Account,
        db: Session,
        source: Source = Source.ESE,
        period: str | None = None,
    ) -> DashboardImportResponse:
        return self.imports.import_workbook(request, account, db, source, period)

    def list_imports(self, db: Session, limit: int) -> DashboardImportListResponse:
        return self.imports.list_imports(db, limit)

    def list_admin_imports(
        self, db: Session, limit: int
    ) -> DashboardImportListResponse:
        return self.imports.list_admin_imports(db, limit)

    def delete_import(
        self, db: Session, import_id: str, account: Account | None = None
    ) -> None:
        self.imports.delete_import(db, import_id, account)

    def restore_import(
        self, db: Session, import_id: str, account: Account
    ) -> DashboardImportRestoreResponse:
        return self.imports.restore_import(db, import_id, account)

    # --- Consulta -------------------------------------------------------------

    def get_active_import(
        self, db: Session, slot: str = "ESE"
    ) -> DashboardImportResponse:
        return self.queries.get_active_import(db, slot)

    def get_overview(
        self,
        db: Session,
        import_id: str,
        filters: DashboardFilterQuery,
        page: int,
        page_size: int,
        account: Account | None = None,
    ) -> DashboardOverviewResponse:
        return self.queries.get_overview(
            db, import_id, filters, page, page_size, account
        )

    def get_program(
        self,
        db: Session,
        import_id: str,
        program_id: str,
        filters: DashboardFilterQuery,
        search: str | None,
        page: int,
        page_size: int,
        account: Account | None = None,
    ) -> DashboardProgramResponse:
        return self.queries.get_program(
            db, import_id, program_id, filters, search, page, page_size, account
        )

    def get_results(
        self,
        db: Session,
        import_id: str,
        program_id: str | None,
        semester: str | None,
        search: str | None,
        page: int,
        page_size: int,
        account: Account | None = None,
    ) -> DashboardResultsResponse:
        return self.queries.get_results(
            db, import_id, program_id, semester, search, page, page_size, account
        )

    def get_student(
        self,
        db: Session,
        import_id: str,
        document: str,
        account: Account | None = None,
    ) -> DashboardStudentResponse:
        return self.queries.get_student(db, import_id, document, account)


def _program_name(db: Session, program_id: int | None) -> str | None:
    if program_id is None:
        return None
    program = db.get(AcademicProgram, program_id)
    return program.canonical_name if program is not None else f"Programa {program_id}"
