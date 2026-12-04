"""Trazabilidad por estudiante (roles, paso 3b): sus pruebas una por una.

- **Quién es:** el estudiante resuelto (``student_id``) de ESE y CORHUILA. Las
  filas de CORHUILA que no se cruzaron con ningún estudiante no aparecen.
- **Cada evaluación** muestra su prueba y momento (el momento es de la
  evaluación, no del estudiante), el semestre en que la presentó si se conoce
  (el del archivo; si no, el de matriculados de ese periodo), el programa, el
  promedio y el nivel de las 4 competencias comunes.
- **Semestre actual:** el del archivo de matriculados más reciente donde está.
- **Momento 4** (histórico de 2024) aparece en la lista de evaluaciones, pero no
  es una etapa.
- **Etapas** M1 → M2 → CORHUILA → M3 (mismos semestres que el progreso por
  programa): presentada, no presentó, sin registro (ya le tocaba), en curso
  (le toca en su semestre actual) o pendiente (le toca más adelante).
- **Alcance:** el decano y el director de programa solo ven estudiantes con
  alguna prueba, o matrícula, en sus programas.
- **Lista:** todos los estudiantes (con alcance), de a ``PAGE_SIZE``, cada uno
  con su semestre actual y sus 4 etapas, como una tabla de Progreso por
  programa. Primero los de pruebas más recientes (2026-2, 2026-1… y así
  hacia atrás) y, en cada periodo, por nombre. La búsqueda (3 letras o más),
  el programa y el año o periodo la filtran: con año o periodo quedan los que
  presentaron (o tienen registro de) alguna prueba en él.
- **Filtro por prueba y estado** (4 de diciembre de 2026): una etapa (M1, M2,
  CORHUILA o M3) y su estado, el mismo de las columnas: "presentó", "no
  presentó" (el archivo lo marca o ya le tocaba y no hay registro) o "todavía
  no" (le toca en su semestre actual o más adelante). Solo están los
  estudiantes de algún archivo: un matriculado que nunca presentó nada sale en
  la lista de Participación.
"""

import re
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.exceptions import NotFoundError
from modules.enrollment.entities import UPLOAD_ACTIVE, EnrollmentRecord, EnrollmentUpload
from modules.excel.dtos.responses.dashboard import (
    ProgramOptionResponse,
    StudentTraceCompetencyResponse,
    StudentTraceCurrentResponse,
    StudentTraceEvaluationResponse,
    StudentTraceItemResponse,
    StudentTraceResponse,
    StudentTraceSearchResponse,
    StudentTraceStageResponse,
)
from modules.excel.entities.academic import AcademicProgram
from modules.excel.entities.assessment import SIN_PROGRAMA_ID, Source
from modules.excel.entities.competency import COMPARABLE_COMPETENCIES, classify_level
from modules.excel.entities.dashboard import DashboardRecord
from modules.excel.services import dashboard_mappers as mappers
from modules.excel.services.dashboard_normalizer import normalized_key
from modules.excel.services.program_progress_service import (
    STAGES,
    ProgramProgressService,
    Stage,
    record_key,
)

PAGE_SIZE = 25
MAX_PAGE_SIZE = 50
MIN_QUERY = 3
_SEMESTER = re.compile(r"(\d+)")

NOT_FOUND = "El estudiante no existe o no está en tu alcance."
STATUS_FILTERS: dict[str, frozenset[str]] = {
    "presented": frozenset({"presented"}),
    "not_presented": frozenset({"not_presented", "missing"}),
    "pending": frozenset({"current", "upcoming"}),
}
"""Filtro de estado → estados de etapa que entran."""


def semester_number(value: str | None) -> int | None:
    """``"SEMESTRE 6"`` → ``6``."""
    match = _SEMESTER.search(value or "")
    return int(match.group(1)) if match else None


def stage_of(record: DashboardRecord) -> Stage | None:
    for stage in STAGES:
        if stage.source.value == record.source and (
            stage.source is Source.CORHUILA or stage.moment == record.moment_number
        ):
            return stage
    return None


@dataclass
class _Student:
    student_id: int
    records: list[DashboardRecord] = field(default_factory=list)

    @property
    def latest(self) -> DashboardRecord:
        return max(self.records, key=_record_order)


def _record_order(record: DashboardRecord):
    stage = stage_of(record)
    return (record.period or "", STAGES.index(stage) if stage else len(STAGES), record.source_row_number)


def _stage_key_and_label(record: DashboardRecord) -> tuple[str, str]:
    """Etapa de la evaluación; el Momento 4 (y un momento desconocido) no es etapa."""
    stage = stage_of(record)
    if stage is not None:
        return stage.key, stage.label
    if record.moment_number is not None:
        return f"M{record.moment_number}", f"ESE · Momento {record.moment_number}"
    return "ESE", "ESE" if record.source == Source.ESE.value else record.source


@dataclass(frozen=True)
class _Enrollment:
    period: str
    semester: int | None
    program_id: str | None
    program_name: str


class StudentTraceService:
    def __init__(self, progress: ProgramProgressService) -> None:
        self.progress = progress

    # --- Casos de uso -----------------------------------------------------

    def search(
        self,
        db: Session,
        query: str | None = None,
        program_id: str | None = None,
        scope: frozenset[str] | None = None,
        page: int = 1,
        page_size: int = PAGE_SIZE,
        year: int | None = None,
        period: str | None = None,
        stage: str | None = None,
        status: str | None = None,
    ) -> StudentTraceSearchResponse:
        """Todos los estudiantes, de a ``page_size``, con su semestre y sus etapas.

        ``query`` (3 letras o más; con menos no filtra) busca en nombre,
        documento y correo; ``program_id`` deja los de un programa; ``year``
        (``2026``) o ``period`` (``2026-2``), los que tienen alguna prueba en él;
        ``stage`` (``M1``…) con ``status`` (``presented``, ``not_presented`` o
        ``pending``), los que están así en esa etapa. Con solo uno de los dos,
        ``stage`` sin estado no filtra y ``status`` sin etapa vale para cualquiera.
        """
        text = normalized_key(query or "")
        if len(text) < MIN_QUERY:
            text = ""
        visible = [
            student for student in self._students(db).values()
            if scope is None or {r.program_id for r in student.records} & scope
        ]
        options = {
            r.program_id: r.program_name
            for student in visible for r in student.records
            if scope is None or r.program_id in scope
        }
        periods = sorted({r.period for s in visible for r in s.records if r.period}, reverse=True)

        def in_time(student: _Student) -> bool:
            if period is not None:
                return any(r.period == period for r in student.records)
            if year is not None:
                return any((r.period or "").startswith(f"{year}-") for r in student.records)
            return True

        matches = [
            student for student in visible
            if (program_id is None or any(r.program_id == program_id for r in student.records))
            and (not text or any(text in _haystack(r) for r in student.records))
            and in_time(student)
        ]
        wanted = STATUS_FILTERS.get(status or "")
        if wanted is not None:
            stages = [s for s in STAGES if s.key == stage] if stage else list(STAGES)
            semesters = _current_semesters(self._enrollments(db, matches))
            matches = [
                student for student in matches
                if any(
                    stage_status(student, item, semesters.get(student.student_id)) in wanted
                    for item in stages
                )
            ]
        # Primero los de pruebas más recientes; en el mismo periodo, por nombre.
        matches.sort(key=lambda s: (normalized_key(s.latest.name), s.student_id))
        matches.sort(key=_last_period, reverse=True)
        total_pages = max(1, -(-len(matches) // page_size))
        page = min(max(1, page), total_pages)
        shown = matches[(page - 1) * page_size : page * page_size]
        enrollments = self._enrollments(db, shown)
        return StudentTraceSearchResponse(
            items=[_item(student, enrollments.get(student.student_id, [])) for student in shown],
            total=len(matches),
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            periods=periods,
            programs=[
                ProgramOptionResponse(program_id=key, name=name)
                for key, name in sorted(
                    options.items(),
                    key=lambda item: (item[0] == SIN_PROGRAMA_ID, normalized_key(item[1])),
                )
            ],
        )

    def student(
        self, db: Session, student_id: int, scope: frozenset[str] | None = None
    ) -> StudentTraceResponse:
        student = self._students(db).get(student_id)
        if student is None:
            raise NotFoundError(NOT_FOUND)
        enrollments = self._enrollments(db, [student]).get(student.student_id, [])
        programs = {r.program_id for r in student.records} | {
            e.program_id for e in enrollments if e.program_id
        }
        if scope is not None and not programs & scope:
            raise NotFoundError(NOT_FOUND)

        current, evaluations, stages = _trace(student, enrollments)
        upcoming = next((s for s in stages if s.status in ("current", "upcoming")), None)
        latest = student.latest
        names = {r.program_id: r.program_name for r in student.records}
        return StudentTraceResponse(
            student_id=student.student_id,
            name=latest.name,
            document=latest.document,
            document_type=next((r.document_type for r in reversed(student.records) if r.document_type), None),
            emails=sorted({r.email for r in student.records if r.email}),
            programs=[
                ProgramOptionResponse(program_id=key, name=name)
                for key, name in sorted(names.items(), key=lambda item: normalized_key(item[1]))
                if key != SIN_PROGRAMA_ID
            ],
            current=(
                StudentTraceCurrentResponse(
                    period=current.period, semester=current.semester,
                    program_id=current.program_id, program=current.program_name,
                )
                if current else None
            ),
            next_stage=upcoming.label if upcoming else None,
            stages=stages,
            evaluations=evaluations,
        )

    # --- Apoyo ------------------------------------------------------------

    def _students(self, db: Session) -> dict[int, _Student]:
        ese, corhuila = self.progress.sources(db)
        students: dict[int, _Student] = {}
        datasets = ([ese] if ese is not None else []) + list(corhuila.values())
        for dataset in datasets:
            for record in dataset.records:
                if record.student_id is None:
                    continue
                students.setdefault(record.student_id, _Student(record.student_id)).records.append(record)
        return students

    @staticmethod
    def _enrollments(db: Session, students: list[_Student]) -> dict[int, list[_Enrollment]]:
        """Filas de cada estudiante en los matriculados activos (una por periodo)."""
        owners: dict[str, set[int]] = {}
        for student in students:
            for record in student.records:
                key = record_key(record)
                if key is not None:
                    owners.setdefault(key, set()).add(student.student_id)
        if not owners:
            return {}
        rows = db.execute(
            select(
                EnrollmentRecord.document_key,
                EnrollmentRecord.period, EnrollmentRecord.semester,
                EnrollmentRecord.program_key, EnrollmentRecord.program_name,
            )
            .join(EnrollmentUpload, EnrollmentUpload.id == EnrollmentRecord.upload_id)
            .where(
                EnrollmentUpload.status == UPLOAD_ACTIVE,
                EnrollmentRecord.document_key.in_(owners),
            )
            .order_by(EnrollmentRecord.source_row_number)
        ).all()
        catalog = dict(
            db.execute(
                select(AcademicProgram.normalized_key, AcademicProgram.id).where(
                    AcademicProgram.normalized_key.in_({row.program_key for row in rows})
                )
            ).all()
        ) if rows else {}
        by_student: dict[int, dict[str, _Enrollment]] = {}
        for document_key, period, semester, program_key, program_name in rows:
            for student_id in owners[document_key]:
                # Doble programa: queda el primero del archivo como programa actual.
                by_student.setdefault(student_id, {}).setdefault(period, _Enrollment(
                    period=period,
                    semester=semester,
                    program_id=str(catalog[program_key]) if program_key in catalog else None,
                    program_name=program_name,
                ))
        return {student_id: list(items.values()) for student_id, items in by_student.items()}


# --- Funciones de apoyo -------------------------------------------------------


def _current_semesters(enrollments: dict[int, list[_Enrollment]]) -> dict[int, int | None]:
    """Semestre de la matrícula más reciente de cada estudiante."""
    return {
        student_id: max(items, key=lambda e: e.period).semester
        for student_id, items in enrollments.items() if items
    }


def status_of(stage: Stage, has_rows: bool, presented: bool, semester: int | None) -> str:
    """Estado de una etapa: presentada, no presentó, sin registro, en curso o pendiente."""
    if presented:
        return "presented"
    if has_rows:
        return "not_presented"
    if semester is None or semester > max(stage.semesters):
        return "missing"
    if semester in stage.semesters:
        return "current"
    return "upcoming"


def stage_status(student: _Student, stage: Stage, semester: int | None) -> str:
    own = [r for r in student.records if stage_of(r) is stage]
    return status_of(stage, bool(own), any(r.presented for r in own), semester)


def _last_period(student: _Student) -> str:
    """Periodo de su prueba más reciente (``""`` si ninguna trae periodo)."""
    return max((r.period for r in student.records if r.period), default="")


def _haystack(record: DashboardRecord) -> str:
    return normalized_key(" ".join(
        part for part in (record.name, record.document, record.email) if part
    ))


def _trace(student: _Student, enrollments: list[_Enrollment]):
    """Matrícula más reciente, evaluaciones en orden y estado de las 4 etapas."""
    by_period = {e.period: e for e in enrollments}
    current = max(enrollments, key=lambda e: e.period) if enrollments else None
    evaluations = [
        _evaluation(record, by_period.get(record.period))
        for record in sorted(student.records, key=_record_order)
    ]
    return current, evaluations, _stages(evaluations, current.semester if current else None)


def _item(student: _Student, enrollments: list[_Enrollment]) -> StudentTraceItemResponse:
    latest = student.latest
    _, label = _stage_key_and_label(latest)
    programs = sorted({r.program_name for r in student.records if r.program_id != SIN_PROGRAMA_ID})
    current, _, stages = _trace(student, enrollments)
    return StudentTraceItemResponse(
        student_id=student.student_id,
        name=latest.name,
        document=latest.document,
        document_type=latest.document_type,
        programs=programs,
        tests=len(student.records),
        last_test=f"{label} · {latest.period}" if latest.period else label,
        current_period=current.period if current else None,
        current_semester=current.semester if current else None,
        stages=stages,
    )


def _evaluation(
    record: DashboardRecord, enrollment: _Enrollment | None
) -> StudentTraceEvaluationResponse:
    stage_key, label = _stage_key_and_label(record)
    semester = semester_number(record.semester)
    semester_source = "archivo" if semester is not None else None
    if semester is None and enrollment is not None and enrollment.semester is not None:
        semester, semester_source = enrollment.semester, "matriculados"
    metrics = mappers.metrics_response([record])
    scores = mappers.scores(record)
    return StudentTraceEvaluationResponse(
        period=record.period,
        stage=stage_key,
        label=label,
        source=record.source,
        moment=record.moment_number,
        semester=semester,
        semester_source=semester_source,
        program_id=record.program_id,
        program=record.program_name,
        presented=bool(record.presented),
        average=metrics.average_general if record.presented else None,
        level=metrics.average_level if record.presented else None,
        competencies=[
            StudentTraceCompetencyResponse(
                key=competency.key,
                label=competency.label,
                score=scores[competency.key] if record.presented else None,
                level=classify_level(competency, scores[competency.key]) if record.presented else None,
            )
            for competency in COMPARABLE_COMPETENCIES
        ],
    )


def _stages(
    evaluations: list[StudentTraceEvaluationResponse], semester: int | None
) -> list[StudentTraceStageResponse]:
    result = []
    for stage in STAGES:
        own = [e for e in evaluations if e.stage == stage.key]
        presented = [e for e in own if e.presented]
        latest = presented[-1] if presented else (own[-1] if own else None)
        status = status_of(stage, bool(own), bool(presented), semester)
        result.append(StudentTraceStageResponse(
            key=stage.key,
            label=stage.label,
            semesters=stage.semesters_label,
            status=status,
            period=latest.period if latest else None,
            average=latest.average if latest else None,
            level=latest.level if latest else None,
        ))
    return result
