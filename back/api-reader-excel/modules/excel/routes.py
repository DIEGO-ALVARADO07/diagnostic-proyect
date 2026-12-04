from collections.abc import Awaitable, Callable
from dataclasses import asdict
from http import HTTPStatus
import logging
from time import perf_counter

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.routing import APIRoute
from starlette.requests import Request
from starlette.responses import Response

from modules.excel.dtos.requests.dashboard import DashboardFilterQuery
from modules.excel.entities.assessment import Source, active_slot
from modules.excel.dtos.requests.read_workbook import ReadWorkbookRequest
from modules.excel.dtos.responses.dashboard import (
    ParticipationMissingResponse,
    ParticipationResponse,
    DashboardImportListResponse,
    DashboardImportResponse,
    DashboardImportRestoreResponse,
    DashboardOverviewResponse,
    DashboardProgramResponse,
    DashboardResultsResponse,
    AssignProgramRequest,
    CorhuilaResolveResponse,
    DashboardCompareResponse,
    DashboardStudentResponse,
    ProgramProgressHistoryResponse,
    ProgramProgressResponse,
    StudentTraceResponse,
    StudentTraceSearchResponse,
    ProgramCatalogResponse,
    ProgramLookupResponse,
    ReviewStudentResponse,
    ReviewStudentsResponse,
    StudentLevelsResponse,
)
from modules.excel.dtos.responses.read_workbook import ReadWorkbookResponse
from modules.excel.services.excel_service import ExcelService, MAX_UPLOAD_BYTES
from modules.excel.services.dashboard_service import DashboardService, MAX_PAGE_SIZE
from modules.excel.services.program_resolution import (
    lookup_program,
    students_without_program,
)
from core.db_session import DbSession
from core.exceptions import ApplicationError
from modules.faculties.scope import program_scope
from modules.security.dependencies import (
    CurrentAccount,
    require_any_permission,
    require_permission,
    require_superadmin,
)
from modules.security.entities.permission import PermissionCode

logger = logging.getLogger(__name__)


class TimedExcelRoute(APIRoute):
    def get_route_handler(
        self,
    ) -> Callable[[Request], Awaitable[Response]]:
        original_handler = super().get_route_handler()

        async def timed_handler(request: Request) -> Response:
            started = perf_counter()
            response = await original_handler(request)
            logger.info(
                "Excel HTTP request completed: status=%d response_bytes=%s elapsed_seconds=%.3f",
                response.status_code,
                response.headers.get("content-length", "unknown"),
                perf_counter() - started,
            )
            return response

        return timed_handler


# Periodo del año: AAAA-1 (antes de junio) o AAAA-2 (después de junio).
PERIOD_PATTERN = r"^\d{4}-[12]$"


router = APIRouter(
    prefix="/excel", tags=["excel"], route_class=TimedExcelRoute
)
dashboard_service = DashboardService()


@router.post(
    "/read",
    status_code=status.HTTP_200_OK,
    response_model=ReadWorkbookResponse,
    dependencies=[Depends(require_permission(PermissionCode.UPLOAD_EXCEL))],
)
async def upload_and_read_excel(
    file: UploadFile = File(...),
    sheet_name: str | None = Form(default=None),
) -> ReadWorkbookResponse:
    service = ExcelService()
    filename = file.filename or ""
    service.validate_upload(filename)
    upload_started = perf_counter()
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    logger.info(
        "Excel upload buffered: bytes=%d elapsed_seconds=%.3f",
        len(content),
        perf_counter() - upload_started,
    )
    request = ReadWorkbookRequest(
        filename=filename,
        content=content,
        sheet_name=sheet_name,
    )
    return await run_in_threadpool(
        service.read,
        request,
    )


@router.post(
    "/dashboard/import",
    status_code=status.HTTP_200_OK,
    response_model=DashboardImportResponse,
    dependencies=[Depends(require_permission(PermissionCode.UPLOAD_EXCEL))],
)
async def upload_dashboard_workbook(
    account: CurrentAccount,
    db: DbSession,
    file: UploadFile = File(...),
    source: Source = Form(...),
    period: str = Form(..., pattern=PERIOD_PATTERN),
) -> DashboardImportResponse:
    """Importa el Excel de ESE o de CORHUILA.

    ``source`` y ``period`` son obligatorios: cada periodo (``AAAA-1``,
    ``AAAA-2``) se carga con su archivo de ESE y su archivo de CORHUILA.
    """
    filename = file.filename or ""
    dashboard_service.validate_upload(filename)
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    request = ReadWorkbookRequest(filename=filename, content=content)
    return await run_in_threadpool(
        dashboard_service.import_workbook,
        request,
        account,
        db,
        source,
        period,
    )


def _dashboard_filters(
    year: int | None,
    simulation: str | None,
    group: str | None,
    test_type: str | None,
    presented: bool | None,
    period: str | None = None,
    moment: int | None = None,
) -> DashboardFilterQuery:
    return DashboardFilterQuery(
        year=year,
        period=period,
        moment=moment,
        simulation=simulation,
        group=group,
        test_type=test_type,
        presented=presented,
    )


@router.get(
    "/dashboard/active",
    response_model=DashboardImportResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_RESULTS))],
)
async def get_active_dashboard(
    db: DbSession,
    source: Source = Source.ESE,
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
) -> DashboardImportResponse:
    """Importación activa de ESE (por defecto) o de CORHUILA en un periodo."""
    try:
        slot = active_slot(source, period)
    except ValueError as error:
        raise ApplicationError(
            HTTPStatus.UNPROCESSABLE_ENTITY, str(error)
        ) from None
    return await run_in_threadpool(dashboard_service.get_active_import, db, slot)


@router.get(
    "/dashboard/program-lookup",
    response_model=ProgramLookupResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_RESULTS))],
)
async def lookup_student_program(
    db: DbSession,
    document: str | None = Query(default=None, max_length=80),
    email: str | None = Query(default=None, max_length=320),
    full_name: str | None = Query(default=None, max_length=500),
) -> ProgramLookupResponse:
    """Busca en el histórico de ESE al estudiante y su programa actual.

    Orden: documento, nombre completo único (el correo desempata) y correo.
    El programa es el manual o el del registro de ESE más reciente.
    """
    if not any((document, email, full_name)):
        raise ApplicationError(
            HTTPStatus.UNPROCESSABLE_ENTITY,
            "Indica el documento, el correo o el nombre completo.",
        )
    result = await run_in_threadpool(
        lookup_program, db, document, email, full_name
    )
    return ProgramLookupResponse(**{**asdict(result), "match": result.match.value})


@router.get(
    "/dashboard/compare",
    response_model=DashboardCompareResponse,
    dependencies=[
        Depends(
            require_any_permission(
                PermissionCode.VIEW_RESULTS, PermissionCode.VIEW_PROGRAMS
            )
        )
    ],
)
async def get_dashboard_compare(
    db: DbSession,
    account: CurrentAccount,
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
    moment: int | None = Query(default=None, ge=1, le=4),
    program_id: str | None = Query(default=None, max_length=40),
) -> DashboardCompareResponse:
    """Dashboard principal: ESE frente a CORHUILA en un periodo.

    ``period`` (``2026-1``) elige el periodo; sin él, el último cargado.
    ``filters.periods`` trae los que tienen datos. ``moment`` filtra ESE
    (CORHUILA tiene momento único); ``program_id`` filtra ambas
    (``sin-programa`` = estudiantes sin programa). El histórico de ESE está en
    ``GET /excel/dashboard/{import_id}``.

    Lo usan el Dashboard (``view_results``) y Programas (``view_programs``).
    El decano y el director de programa solo reciben sus programas
    (``scope_programs`` los lista).
    """
    scope = await run_in_threadpool(program_scope, db, account)
    return await run_in_threadpool(
        dashboard_service.compare, db, moment, program_id, period, scope
    )


@router.get(
    "/dashboard/progress",
    response_model=ProgramProgressResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_PROGRAMS))],
)
async def get_program_progress(
    db: DbSession,
    account: CurrentAccount,
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
) -> ProgramProgressResponse:
    """Progreso por programa en un periodo: M1 → M2 → CORHUILA → M3.

    Cada etapa trae el promedio del archivo y, si hay matriculados del
    periodo, el promedio estricto (los que debían presentar y no lo hicieron
    cuentan 0). El decano y el director de programa solo reciben los suyos.
    """
    scope = await run_in_threadpool(program_scope, db, account)
    return await run_in_threadpool(dashboard_service.progress.overview, db, period, scope)


@router.get(
    "/dashboard/participation",
    response_model=ParticipationResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_PARTICIPATION))],
)
async def get_participation(
    db: DbSession,
    account: CurrentAccount,
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
) -> ParticipationResponse:
    """Participación por programa en un periodo: debían presentar (matriculados),
    presentaron, faltan y el %, en cada prueba (M1, M2, CORHUILA y M3) y en
    todas, con el estado frente a la meta (80 %) y el umbral crítico (60 %).
    """
    scope = await run_in_threadpool(program_scope, db, account)
    return await run_in_threadpool(dashboard_service.participation.overview, db, period, scope)


@router.get(
    "/dashboard/participation/missing",
    response_model=ParticipationMissingResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_PARTICIPATION))],
)
async def get_participation_missing(
    db: DbSession,
    account: CurrentAccount,
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
    test: str = Query(default="all", pattern=r"^(all|ESE|M1|M2|CORHUILA|M3)$"),
    program_id: str | None = Query(default=None, max_length=40),
    search: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=50),
) -> ParticipationMissingResponse:
    """Quiénes debían presentar (matriculados) y no lo hicieron, con su nombre,
    documento, programa, semestre y las pruebas que les faltan. ``test`` deja
    una prueba, solo ESE o todas. ``404`` si el programa no está en el alcance.
    """
    scope = await run_in_threadpool(program_scope, db, account)
    return await run_in_threadpool(
        dashboard_service.participation.missing,
        db, period, test, program_id, search, page, page_size, scope,
    )


@router.get(
    "/dashboard/progress/{program_id}",
    response_model=ProgramProgressHistoryResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_PROGRAMS))],
)
async def get_program_progress_history(
    db: DbSession, account: CurrentAccount, program_id: str
) -> ProgramProgressHistoryResponse:
    """Un programa periodo a periodo, con las mismas etapas. ``404`` fuera del alcance."""
    scope = await run_in_threadpool(program_scope, db, account)
    return await run_in_threadpool(
        dashboard_service.progress.history, db, program_id, scope
    )


@router.get(
    "/dashboard/trace/students",
    response_model=StudentTraceSearchResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_PROGRAMS))],
)
async def search_student_trace(
    db: DbSession,
    account: CurrentAccount,
    search: str | None = Query(default=None, max_length=120),
    program_id: str | None = Query(default=None, max_length=40),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=50),
    year: int | None = Query(default=None, ge=2000, le=2100),
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
    stage: str | None = Query(default=None, pattern=r"^(M1|M2|CORHUILA|M3)$"),
    status: str | None = Query(default=None, pattern=r"^(presented|not_presented|pending)$"),
) -> StudentTraceSearchResponse:
    """Todos los estudiantes por páginas, cada uno con su semestre actual y sus
    4 etapas (M1, M2, CORHUILA y M3).

    Primero los de pruebas más recientes. ``search`` (3 letras o más) filtra
    por nombre, documento o correo; ``program_id``, por programa; ``year`` o
    ``period``, los que tienen alguna prueba en él; ``stage`` y ``status``
    (``presented``, ``not_presented`` o ``pending``), los que están así en esa
    prueba. El decano y el director de programa solo reciben estudiantes de sus
    programas.
    """
    scope = await run_in_threadpool(program_scope, db, account)
    return await run_in_threadpool(
        dashboard_service.student_trace.search,
        db, search, program_id, scope, page, page_size, year, period, stage, status,
    )


@router.get(
    "/dashboard/trace/students/{student_id}",
    response_model=StudentTraceResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_PROGRAMS))],
)
async def get_student_trace(
    db: DbSession, account: CurrentAccount, student_id: int
) -> StudentTraceResponse:
    """Un estudiante: semestre actual, etapas M1 → M2 → CORHUILA → M3 y sus pruebas.

    ``404`` si no existe o no está en el alcance de la cuenta.
    """
    scope = await run_in_threadpool(program_scope, db, account)
    return await run_in_threadpool(
        dashboard_service.student_trace.student, db, student_id, scope
    )


@router.get(
    "/dashboard/students",
    response_model=StudentLevelsResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_STUDENTS))],
)
async def list_students_by_level(
    db: DbSession,
    account: CurrentAccount,
    period: str | None = Query(default=None, pattern=r"^(\d{4}-[12]|all)$"),
    level: str | None = Query(default=None, pattern=r"^([1-4]|sin-resultado)$"),
    program_id: str | None = Query(default=None, max_length=40),
    search: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=MAX_PAGE_SIZE),
) -> StudentLevelsResponse:
    """Estudiantes de los Excel (ESE y CORHUILA juntos) por nivel.

    ``period`` (``2026-2``) deja los de ese periodo, con el nivel de ese
    periodo; sin él, el último con datos; ``all`` es el histórico (cada uno con
    su periodo más reciente con puntajes). ``groups`` cuenta cuántos hay en Nivel 1–4 y "Sin resultado" (con la
    búsqueda y el programa aplicados); ``level`` deja la lista en un grupo.

    El decano y el director de programa solo reciben los estudiantes de sus
    programas (y solo esos programas en el filtro).
    """
    scope = await run_in_threadpool(program_scope, db, account)
    return await run_in_threadpool(
        dashboard_service.list_students,
        db,
        level,
        program_id,
        search.strip() if search else None,
        page,
        page_size,
        period,
        scope,
    )


@router.get(
    "/dashboard/catalog/programs",
    response_model=ProgramCatalogResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_RESULTS))],
)
async def get_program_catalog(db: DbSession) -> ProgramCatalogResponse:
    """Programas para asignar a mano a un estudiante "por revisar"."""
    return await run_in_threadpool(dashboard_service.program_catalog, db)


@router.put(
    "/dashboard/review/students/{student_id}/program",
    response_model=CorhuilaResolveResponse,
    dependencies=[Depends(require_permission(PermissionCode.MANAGE_CORHUILA_PROGRAMS))],
)
async def assign_student_program(
    db: DbSession,
    account: CurrentAccount,
    student_id: int,
    body: AssignProgramRequest,
) -> CorhuilaResolveResponse:
    """Asigna (o quita con ``null``) el programa manual del estudiante.

    Se guarda en el estudiante, manda sobre ESE y se aplica a sus filas de
    CORHUILA, que pasan a promediar en ese programa.
    """
    return await run_in_threadpool(
        dashboard_service.assign_student_program,
        db,
        student_id,
        body.program_id,
        account,
    )


@router.post(
    "/dashboard/corhuila/resolve",
    response_model=CorhuilaResolveResponse,
    dependencies=[Depends(require_permission(PermissionCode.MANAGE_CORHUILA_PROGRAMS))],
)
async def resolve_corhuila(db: DbSession, account: CurrentAccount) -> CorhuilaResolveResponse:
    """Vuelve a cruzar las filas de CORHUILA con el histórico de ESE."""
    return await run_in_threadpool(dashboard_service.resolve_corhuila, db, account)


@router.get(
    "/dashboard/review/without-program",
    response_model=ReviewStudentsResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_RESULTS))],
)
async def list_students_without_program(
    db: DbSession,
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
) -> ReviewStudentsResponse:
    """Estudiantes de CORHUILA sin programa ("por revisar")."""
    rows = await run_in_threadpool(students_without_program, db, period)
    return ReviewStudentsResponse(
        total=len(rows),
        students=[
            ReviewStudentResponse(
                import_id=row.import_id,
                period=row.period,
                source_row_number=row.source_row_number,
                student_id=row.student_id,
                name=" ".join(
                    part
                    for part in (row.first_name_source, row.last_name_source)
                    if part
                ),
                email=row.email_source,
                document=row.document_number_source,
                match=row.student_match,
            )
            for row in rows
        ],
    )


@router.get(
    "/dashboard/imports",
    response_model=DashboardImportListResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_HISTORY))],
)
async def list_dashboard_imports(
    db: DbSession,
    limit: int = Query(default=20, ge=1, le=100),
) -> DashboardImportListResponse:
    return await run_in_threadpool(dashboard_service.list_imports, db, limit)


@router.get(
    "/dashboard/admin/imports",
    response_model=DashboardImportListResponse,
    dependencies=[Depends(require_permission(PermissionCode.MANAGE_IMPORTS))],
)
async def list_admin_dashboard_imports(
    db: DbSession,
    limit: int = Query(default=100, ge=1, le=100),
) -> DashboardImportListResponse:
    return await run_in_threadpool(
        dashboard_service.list_admin_imports, db, limit
    )


@router.delete(
    "/dashboard/imports/{import_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    dependencies=[Depends(require_permission(PermissionCode.MANAGE_IMPORTS))],
)
async def delete_dashboard_import(
    db: DbSession, account: CurrentAccount, import_id: str
) -> Response:
    """Desactivación lógica: se conserva y se puede restaurar."""
    await run_in_threadpool(dashboard_service.delete_import, db, import_id, account)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/dashboard/imports/{import_id}/restore",
    response_model=DashboardImportRestoreResponse,
    dependencies=[Depends(require_superadmin)],
)
async def restore_dashboard_import(
    db: DbSession, account: CurrentAccount, import_id: str
) -> DashboardImportRestoreResponse:
    """Restaura una importación desactivada.

    Vuelve a ser la activa si su espacio (ESE, o CORHUILA del periodo) no tiene
    otra; si no, queda como histórica.
    """
    return await run_in_threadpool(
        dashboard_service.restore_import, db, import_id, account
    )


@router.get(
    "/dashboard/{import_id}",
    response_model=DashboardOverviewResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_RESULTS))],
)
async def get_dashboard_overview(
    db: DbSession,
    account: CurrentAccount,
    import_id: str,
    year: int | None = None,
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
    moment: int | None = Query(default=None, ge=1, le=4),
    simulation: str | None = None,
    group: str | None = None,
    test_type: str | None = None,
    presented: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=MAX_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
) -> DashboardOverviewResponse:
    return await run_in_threadpool(
        dashboard_service.get_overview,
        db,
        import_id,
        _dashboard_filters(
            year, simulation, group, test_type, presented,
            period, moment,
        ),
        page,
        page_size,
        account,
    )


@router.get(
    "/dashboard/{import_id}/programs/{program_id}",
    response_model=DashboardProgramResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_RESULTS))],
)
async def get_dashboard_program(
    db: DbSession,
    account: CurrentAccount,
    import_id: str,
    program_id: str,
    year: int | None = None,
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
    moment: int | None = Query(default=None, ge=1, le=4),
    simulation: str | None = None,
    group: str | None = None,
    test_type: str | None = None,
    presented: bool | None = None,
    search: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=MAX_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
) -> DashboardProgramResponse:
    return await run_in_threadpool(
        dashboard_service.get_program,
        db,
        import_id,
        program_id,
        _dashboard_filters(
            year, simulation, group, test_type, presented,
            period, moment,
        ),
        search,
        page,
        page_size,
        account,
    )


@router.get(
    "/dashboard/{import_id}/results",
    response_model=DashboardResultsResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_RESULTS))],
)
async def get_dashboard_results(
    db: DbSession,
    account: CurrentAccount,
    import_id: str,
    program_id: str | None = Query(
        default=None, pattern=r"^([1-9][0-9]{0,9}|sin-programa)$"
    ),
    semester: str | None = Query(default=None, max_length=60),
    search: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=MAX_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
) -> DashboardResultsResponse:
    """Filas de una importación (CORHUILA o ESE) con filtros y búsqueda.

    ``program_id`` deja un programa (``sin-programa`` incluido); ``semester``
    uno de ``semester_options`` (``sin-semestre`` = sin dato); ``search`` busca
    cada palabra en nombre, documento, correo y programa. ``metrics`` y
    ``programs`` no usan la búsqueda: sirven para los KPIs y la gráfica.
    """
    return await run_in_threadpool(
        dashboard_service.get_results,
        db,
        import_id,
        program_id,
        semester.strip() or None if semester else None,
        search.strip() or None if search else None,
        page,
        page_size,
        account,
    )


@router.get(
    "/dashboard/{import_id}/students/{document}",
    response_model=DashboardStudentResponse,
    dependencies=[Depends(require_permission(PermissionCode.VIEW_RESULTS))],
)
async def get_dashboard_student(
    db: DbSession,
    account: CurrentAccount,
    import_id: str,
    document: str,
) -> DashboardStudentResponse:
    """Historial del estudiante. ``document`` acepta el correo o el documento."""
    return await run_in_threadpool(
        dashboard_service.get_student,
        db,
        import_id,
        document,
        account,
    )
