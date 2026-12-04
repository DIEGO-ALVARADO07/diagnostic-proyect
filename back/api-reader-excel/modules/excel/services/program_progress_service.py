"""Progreso por programa (roles, paso 3a): M1 → M2 → CORHUILA → M3 en un periodo.

Reglas (acordadas con el usuario el 2 de diciembre de 2026):

- **Etapas:** ESE Momento 1, ESE Momento 2, CORHUILA y ESE Momento 3. El
  Momento 4 solo existe en el histórico de 2024 y no entra.
- **Quién debía presentar** cada etapa sale del archivo de matriculados **del
  mismo periodo**: M1 = semestre 1, M2 = semestre 4, CORHUILA = semestres 5 y
  6, M3 = semestre 7. Los rangos de semestre (``ESE_MOMENT_SEMESTERS``) quedan
  como etiqueta; con ellos M1 esperaría a los de semestres 1–3, y en 2026-2
  casi todos los que presentaron M1 estaban en semestre 1.
- **Promedio del archivo:** el mismo del Dashboard (``average_general``: las 4
  competencias comunes de los que presentaron).
- **Promedio estricto:** el del archivo repartido entre todos los que debían
  presentar; los que no presentaron cuentan 0. Formula:
  ``promedio × presentaron / (presentaron + ausentes)``.
- **Ausentes:** los que debían presentar (matriculados) y no presentaron esa
  prueba en el periodo en **ningún** programa, más los que el archivo marca
  como "no presentó". Quien presentó sin estar en el grupo esperado (por
  ejemplo, un semestre distinto) cuenta como presentado: nunca se pierde.
- **Sin matriculados** del periodo no hay estricto ni ausentes por
  matriculados: se muestra solo el promedio del archivo.
- **Alcance:** con ``scope`` (decano y director de programa) solo salen sus
  programas; "Sin programa" no es de nadie.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.exceptions import NotFoundError
from modules.enrollment.entities import UPLOAD_ACTIVE, EnrollmentRecord, EnrollmentUpload
from modules.excel.dtos.responses.dashboard import (
    ProgramOptionResponse,
    ProgramProgressHistoryResponse,
    ProgramProgressPeriodResponse,
    ProgramProgressResponse,
    ProgramProgressRowResponse,
    ProgressCellResponse,
    ProgressStageResponse,
)
from modules.excel.entities.academic import AcademicProgram, ExcelImport
from modules.excel.entities.assessment import SIN_PROGRAMA_ID, Source
from modules.excel.entities.dashboard import DashboardRecord
from modules.excel.repositories.dashboard_persistence_repository import (
    DashboardPersistenceRepository,
)
from modules.excel.services import dashboard_mappers as mappers
from modules.excel.services.dashboard_compare_service import scope_program_options
from modules.excel.services.dashboard_dataset_loader import DashboardDatasetLoader
from modules.excel.services.dashboard_normalizer import document_value, normalized_key


@dataclass(frozen=True)
class Stage:
    key: str
    label: str
    source: Source
    moment: int | None
    semesters: frozenset[int]
    """Semestre(s) en que se debe presentar, según matriculados."""

    @property
    def semesters_label(self) -> str:
        return " y ".join(str(s) for s in sorted(self.semesters))


STAGES: tuple[Stage, ...] = (
    Stage("M1", "ESE · Momento 1", Source.ESE, 1, frozenset({1})),
    Stage("M2", "ESE · Momento 2", Source.ESE, 2, frozenset({4})),
    Stage("CORHUILA", "CORHUILA", Source.CORHUILA, None, frozenset({5, 6})),
    Stage("M3", "ESE · Momento 3", Source.ESE, 3, frozenset({7})),
)

NOTE = (
    "Promedio: el del archivo (4 competencias comunes de los que presentaron). "
    "Estricto: los que debían presentar según matriculados del periodo y no lo "
    "hicieron cuentan 0. Debían presentar: M1 = semestre 1, M2 = semestre 4, "
    "CORHUILA = semestres 5 y 6, M3 = semestre 7."
)


def record_key(record: DashboardRecord) -> str | None:
    """Documento del estudiante como lo guarda matriculados (SHA-256)."""
    document = document_value(record.document)
    return sha256(document.encode("utf-8")).hexdigest() if document else None


@dataclass
class PeriodData:
    """Todo lo de un periodo: filas por etapa y quién debía presentar."""

    loaded: set[str]
    records: dict[str, list[DashboardRecord]]
    """Etapa → filas del periodo."""
    expected: dict[str, dict[str, set[str]]] | None
    """Etapa → programa → documentos que debían presentar; ``None`` = sin matriculados."""
    unmatched_enrollment: int
    names: dict[str, str]


def stage_cell(
    records: list[DashboardRecord],
    expected: set[str] | None,
    presented_anywhere: set[str],
) -> ProgressCellResponse | None:
    """Una etapa de un programa. ``None`` si no hay filas ni nadie que debiera presentar."""
    if not records and not expected:
        return None
    presented = [r for r in records if r.presented]
    not_presented = [r for r in records if not r.presented]
    metrics = mappers.metrics_response(records)
    absent: int | None = None
    strict: float | None = None
    if expected is not None:
        missing = set(expected) - presented_anywhere
        # Los que el archivo marca como "no presentó" y no están ya entre los esperados.
        extra = {record_key(r) for r in not_presented} - missing - presented_anywhere - {None}
        without_document = sum(1 for r in not_presented if record_key(r) is None)
        absent = len(missing) + len(extra) + without_document
        scored = sum(
            1 for r in presented if any(score is not None for score in r.scores.values())
        )
        if scored + absent:
            strict = (metrics.average_general or 0) * scored / (scored + absent)
    return ProgressCellResponse(
        presented=len(presented),
        not_presented=len(not_presented),
        expected=len(expected) if expected is not None else None,
        absent=absent,
        average=metrics.average_general,
        level=metrics.average_level,
        strict_average=strict,
    )


class ProgramProgressService:
    def __init__(
        self,
        persistence: DashboardPersistenceRepository,
        loader: DashboardDatasetLoader,
    ) -> None:
        self.persistence = persistence
        self.loader = loader

    # --- Casos de uso -----------------------------------------------------

    def overview(
        self,
        db: Session,
        period: str | None = None,
        scope: frozenset[str] | None = None,
    ) -> ProgramProgressResponse:
        ese, corhuila = self.sources(db)
        periods = assessment_periods(ese, corhuila)
        enrollment_periods = self.enrollment_periods(db)
        if period is None or period not in periods:
            period = periods[0] if periods else None
        if period is None:
            return ProgramProgressResponse(
                period=None, periods=[], enrollment_periods=enrollment_periods,
                has_enrollment=False, stages=_stage_responses(set()), programs=[],
                scope_programs=scope_program_options(db, scope), unmatched_enrollment=0, note=NOTE,
            )
        data = self.period_data(db, period, ese, corhuila)
        program_ids = period_program_ids(data, scope)
        rows = [
            ProgramProgressRowResponse(
                program_id=program_id,
                name=data.names.get(program_id) or catalog_name(db, program_id),
                stages=_cells(data, program_id),
            )
            for program_id in program_ids
        ]
        rows.sort(key=lambda row: (row.program_id == SIN_PROGRAMA_ID, normalized_key(row.name)))
        return ProgramProgressResponse(
            period=period,
            periods=periods,
            enrollment_periods=enrollment_periods,
            has_enrollment=data.expected is not None,
            stages=_stage_responses(data.loaded),
            programs=rows,
            scope_programs=scope_program_options(db, scope),
            unmatched_enrollment=data.unmatched_enrollment if scope is None else 0,
            note=NOTE,
        )

    def history(
        self,
        db: Session,
        program_id: str,
        scope: frozenset[str] | None = None,
    ) -> ProgramProgressHistoryResponse:
        """Un programa periodo a periodo (del más antiguo al más reciente)."""
        if scope is not None and program_id not in scope:
            raise NotFoundError("El programa no existe o no está en tu alcance.")
        ese, corhuila = self.sources(db)
        rows = []
        name: str | None = None
        for period in reversed(assessment_periods(ese, corhuila)):
            data = self.period_data(db, period, ese, corhuila)
            name = name or data.names.get(program_id)
            rows.append(
                ProgramProgressPeriodResponse(
                    period=period,
                    has_enrollment=data.expected is not None,
                    loaded=[stage.key for stage in STAGES if stage.key in data.loaded],
                    stages=_cells(data, program_id),
                )
            )
        name = name or catalog_name(db, program_id)
        if name is None:
            raise NotFoundError("El programa no existe o no está en tu alcance.")
        return ProgramProgressHistoryResponse(
            program=ProgramOptionResponse(program_id=program_id, name=name),
            stages=_stage_responses({stage.key for stage in STAGES}),
            periods=rows,
            note=NOTE,
        )

    # --- Apoyo ------------------------------------------------------------

    def sources(self, db: Session):
        """Dataset de ESE activo y, por periodo, el de CORHUILA activo."""
        ese_row = self.persistence.get_active_import(db, Source.ESE.value)
        ese = (
            self.loader.load(db, ese_row)
            if ese_row is not None and ese_row.deleted_at is None
            else None
        )
        corhuila = {}
        for active in self.persistence.list_active_imports(db):
            if active.slot.startswith(f"{Source.CORHUILA.value}:"):
                row = db.get(ExcelImport, active.import_id)
                if row is not None and row.deleted_at is None and row.period:
                    corhuila[row.period] = self.loader.load(db, row)
        return ese, corhuila

    @staticmethod
    def enrollment_periods(db: Session) -> list[str]:
        return sorted(
            db.scalars(
                select(EnrollmentUpload.period).where(EnrollmentUpload.status == UPLOAD_ACTIVE)
            ),
            reverse=True,
        )

    def period_data(self, db: Session, period: str, ese, corhuila) -> PeriodData:
        records: dict[str, list[DashboardRecord]] = {stage.key: [] for stage in STAGES}
        names: dict[str, str] = {}
        if ese is not None:
            by_moment = {stage.moment: stage.key for stage in STAGES if stage.source is Source.ESE}
            for record in ese.records:
                key = by_moment.get(record.moment_number)
                if record.period == period and key is not None:
                    records[key].append(record)
                    names.setdefault(record.program_id, ese.program_names[record.program_id])
        if period in corhuila:
            dataset = corhuila[period]
            records["CORHUILA"] = list(dataset.records)
            for record in dataset.records:
                names.setdefault(record.program_id, dataset.program_names[record.program_id])
        loaded = {key for key, items in records.items() if items}
        expected, unmatched = self._expected(db, period)
        return PeriodData(loaded, records, expected, unmatched, names)

    @staticmethod
    def _expected(db: Session, period: str) -> tuple[dict[str, dict[str, set[str]]] | None, int]:
        """Quién debía presentar cada etapa, por programa (``None`` sin matriculados).

        El programa de matriculados se une al catálogo por su nombre normalizado.
        Los que no tienen programa en el catálogo se cuentan aparte.
        """
        upload_id = db.scalar(
            select(EnrollmentUpload.id).where(
                EnrollmentUpload.period == period, EnrollmentUpload.status == UPLOAD_ACTIVE
            )
        )
        if upload_id is None:
            return None, 0
        rows = db.execute(
            select(
                EnrollmentRecord.document_key,
                EnrollmentRecord.program_key,
                EnrollmentRecord.semester,
            ).where(EnrollmentRecord.upload_id == upload_id)
        ).all()
        keys = {program_key for _, program_key, _ in rows}
        catalog = dict(
            db.execute(
                select(AcademicProgram.normalized_key, AcademicProgram.id).where(
                    AcademicProgram.normalized_key.in_(keys)
                )
            ).all()
        ) if keys else {}
        expected: dict[str, dict[str, set[str]]] = {stage.key: {} for stage in STAGES}
        unmatched: set[str] = set()
        for document, program_key, semester in rows:
            for stage in STAGES:
                if semester not in stage.semesters:
                    continue
                program_id = catalog.get(program_key)
                if program_id is None:
                    unmatched.add(document)
                    continue
                expected[stage.key].setdefault(str(program_id), set()).add(document)
        return expected, len(unmatched)


# --- Funciones de apoyo -------------------------------------------------------


def assessment_periods(ese, corhuila) -> list[str]:
    """Periodos con ESE o CORHUILA, del más reciente al más antiguo."""
    periods = set(corhuila)
    if ese is not None:
        periods.update(r.period for r in ese.records if r.period)
    return sorted(periods, reverse=True)


def period_program_ids(data: PeriodData, scope: frozenset[str] | None) -> list[str]:
    """Con alcance, todos los programas de la cuenta (tengan o no datos)."""
    if scope is not None:
        return list(scope)
    ids = {r.program_id for items in data.records.values() for r in items}
    if data.expected is not None:
        for by_program in data.expected.values():
            ids.update(by_program)
    return list(ids)


def _cells(data: PeriodData, program_id: str) -> dict[str, ProgressCellResponse | None]:
    cells: dict[str, ProgressCellResponse | None] = {}
    for stage in STAGES:
        if stage.key not in data.loaded:
            continue  # Prueba sin archivo en el periodo: "a la espera".
        records = data.records[stage.key]
        presented_anywhere = {record_key(r) for r in records if r.presented} - {None}
        expected = (
            data.expected[stage.key].get(program_id, set())
            if data.expected is not None
            else None
        )
        cells[stage.key] = stage_cell(
            [r for r in records if r.program_id == program_id], expected, presented_anywhere
        )
    return cells


def _stage_responses(loaded: Iterable[str]) -> list[ProgressStageResponse]:
    loaded = set(loaded)
    return [
        ProgressStageResponse(
            key=stage.key,
            label=stage.label,
            source=stage.source.value,
            moment=stage.moment,
            semesters=stage.semesters_label,
            loaded=stage.key in loaded,
        )
        for stage in STAGES
    ]


def catalog_name(db: Session, program_id: str) -> str | None:
    if not program_id.isdigit():
        return None
    return db.scalar(
        select(AcademicProgram.canonical_name).where(AcademicProgram.id == int(program_id))
    )
