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

SEARCH_LIMIT = 50
MIN_QUERY = 3
_SEMESTER = re.compile(r"(\d+)")

NOT_FOUND = "El estudiante no existe o no está en tu alcance."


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
        query: str | None,
        program_id: str | None = None,
        scope: frozenset[str] | None = None,
    ) -> StudentTraceSearchResponse:
        """Por nombre, documento o correo (3 letras o más) y/o por programa."""
        text = normalized_key(query or "")
        if len(text) < MIN_QUERY and not program_id:
            return StudentTraceSearchResponse(items=[], total=0, truncated=False)
        if scope is not None and program_id is not None and program_id not in scope:
            return StudentTraceSearchResponse(items=[], total=0, truncated=False)
        matches = []
        for student in self._students(db).values():
            programs = {r.program_id for r in student.records}
            if scope is not None and not programs & scope:
                continue
            if program_id is not None and program_id not in programs:
                continue
            if text and not any(text in _haystack(r) for r in student.records):
                continue
            matches.append(student)
        matches.sort(key=lambda s: normalized_key(s.latest.name))
        return StudentTraceSearchResponse(
            items=[_item(student) for student in matches[:SEARCH_LIMIT]],
            total=len(matches),
            truncated=len(matches) > SEARCH_LIMIT,
        )

    def student(
        self, db: Session, student_id: int, scope: frozenset[str] | None = None
    ) -> StudentTraceResponse:
        student = self._students(db).get(student_id)
        if student is None:
            raise NotFoundError(NOT_FOUND)
        enrollments = self._enrollments(db, student)
        programs = {r.program_id for r in student.records} | {
            e.program_id for e in enrollments if e.program_id
        }
        if scope is not None and not programs & scope:
            raise NotFoundError(NOT_FOUND)

        by_period = {e.period: e for e in enrollments}
        current = max(enrollments, key=lambda e: e.period) if enrollments else None
        evaluations = [
            _evaluation(record, by_period.get(record.period))
            for record in sorted(student.records, key=_record_order)
        ]
        stages = _stages(evaluations, current.semester if current else None)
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
    def _enrollments(db: Session, student: _Student) -> list[_Enrollment]:
        """Sus filas en los archivos de matriculados activos (una por periodo)."""
        keys = {record_key(r) for r in student.records} - {None}
        if not keys:
            return []
        rows = db.execute(
            select(
                EnrollmentRecord.period, EnrollmentRecord.semester,
                EnrollmentRecord.program_key, EnrollmentRecord.program_name,
            )
            .join(EnrollmentUpload, EnrollmentUpload.id == EnrollmentRecord.upload_id)
            .where(
                EnrollmentUpload.status == UPLOAD_ACTIVE,
                EnrollmentRecord.document_key.in_(keys),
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
        enrollments: dict[str, _Enrollment] = {}
        for period, semester, program_key, program_name in rows:
            # Doble programa: queda el primero del archivo como programa actual.
            enrollments.setdefault(period, _Enrollment(
                period=period,
                semester=semester,
                program_id=str(catalog[program_key]) if program_key in catalog else None,
                program_name=program_name,
            ))
        return list(enrollments.values())


# --- Funciones de apoyo -------------------------------------------------------


def _haystack(record: DashboardRecord) -> str:
    return normalized_key(" ".join(
        part for part in (record.name, record.document, record.email) if part
    ))


def _item(student: _Student) -> StudentTraceItemResponse:
    latest = student.latest
    _, label = _stage_key_and_label(latest)
    programs = sorted({r.program_name for r in student.records if r.program_id != SIN_PROGRAMA_ID})
    return StudentTraceItemResponse(
        student_id=student.student_id,
        name=latest.name,
        document=latest.document,
        document_type=latest.document_type,
        programs=programs,
        tests=len(student.records),
        last_test=f"{label} · {latest.period}" if latest.period else label,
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
        if presented:
            status = "presented"
        elif own:
            status = "not_presented"
        elif semester is None or semester > max(stage.semesters):
            status = "missing"
        elif semester in stage.semesters:
            status = "current"
        else:
            status = "upcoming"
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
