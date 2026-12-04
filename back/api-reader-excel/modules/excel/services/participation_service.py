"""Participación por programa: debían presentar, presentaron y faltan.

Pedido del director (4 de diciembre de 2026): ver de una vez, por programa,
cuántos estudiantes debían presentar ESE y CORHUILA, cuántos lo hicieron y el
porcentaje, sin filtros, para hacer el registro más rápido.

Reglas (las mismas del Progreso por programa, para que las cifras coincidan):

- **Pruebas:** ESE Momento 1, ESE Momento 2, CORHUILA y ESE Momento 3 de un
  periodo. Una prueba sin archivo en el periodo queda "a la espera" y no suma.
- **Debían presentar** sale de matriculados del mismo periodo: M1 = semestre 1,
  M2 = semestre 4, CORHUILA = semestres 5 y 6, M3 = semestre 7.
- **Presentaron:** de los que debían presentar en el programa, los que
  presentaron esa prueba en el periodo, en **cualquier** programa.
  **Faltan:** los demás. **%** = presentaron / debían presentar.
- **Fuera del grupo:** los que presentaron en el programa sin estar en el
  grupo esperado (otro semestre). Se informan aparte y no entran en el %.
- **Estado:** "Cumple" desde la meta (80 %), "En riesgo" desde el umbral
  crítico (60 %) y "Crítico" por debajo.
- **Periodos:** solo los que tienen ESE o CORHUILA **y** matriculados. Los
  matriculados cambian cada periodo y sin ellos no se sabe quién debía
  presentar, así que un periodo sin matriculados no se ofrece (pedido del
  usuario, 4 de diciembre de 2026). Si se pide uno así, sale el más reciente.
- **Doble programa:** quien está matriculado en dos programas cuenta en ambos,
  también en el total institucional.
- **Sin programa** (filas de CORHUILA sin programa) no tiene matriculados: solo
  cuántos presentaron.
- **Alcance:** con ``scope`` (decano y director de programa) salen todos los
  programas de la cuenta, tengan o no datos, y nada más: ni "Sin programa" ni
  los matriculados fuera del catálogo. El total es el de sus programas
  ("Total de tus programas").
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.exceptions import NotFoundError
from modules.enrollment.entities import UPLOAD_ACTIVE, EnrollmentRecord, EnrollmentUpload
from modules.excel.dtos.responses.dashboard import (
    ParticipationCellResponse,
    ParticipationMissingResponse,
    ParticipationMissingStudentResponse,
    ParticipationResponse,
    ParticipationRowResponse,
    ParticipationStageResponse,
    ProgramOptionResponse,
)
from modules.excel.entities.academic import AcademicProgram
from modules.excel.entities.assessment import SIN_PROGRAMA_ID
from modules.excel.services.dashboard_normalizer import normalized_key
from modules.excel.services.program_progress_service import (
    STAGES,
    PeriodData,
    ProgramProgressService,
    assessment_periods,
    catalog_name,
    period_program_ids,
    record_key,
)

GOAL = 80.0
CRITICAL = 60.0
TOTAL_ID = "total"
ESE_STAGES = ("M1", "M2", "M3")
TESTS: dict[str, tuple[str, ...]] = {
    "all": tuple(stage.key for stage in STAGES),
    "ESE": ESE_STAGES,
    **{stage.key: (stage.key,) for stage in STAGES},
}
"""Filtro de prueba → etapas que entran."""
MISSING_PAGE_SIZE = 25
MIN_QUERY = 3

NOTE = (
    "Debían presentar según matriculados del periodo: M1 = semestre 1, M2 = semestre 4, "
    "CORHUILA = semestres 5 y 6, M3 = semestre 7. Presentaron: de ellos, los que "
    "presentaron la prueba en el periodo. Quien presentó sin estar en ese grupo "
    "(otro semestre) se informa aparte y no entra en el porcentaje. Quien está en dos "
    "programas cuenta en ambos."
)


def status_of(rate: float | None) -> str | None:
    if rate is None:
        return None
    if rate >= GOAL:
        return "cumple"
    if rate >= CRITICAL:
        return "en_riesgo"
    return "critico"


@dataclass
class _Count:
    """Suma de una o varias pruebas; ``expected``/``missing`` en ``None`` sin matriculados."""

    expected: int | None = None
    presented: int = 0
    missing: int | None = None
    outside: int = 0

    def add(self, other: "_Count") -> None:
        if other.expected is not None:
            self.expected = (self.expected or 0) + other.expected
            self.missing = (self.missing or 0) + (other.missing or 0)
        self.presented += other.presented
        self.outside += other.outside

    def response(self) -> ParticipationCellResponse:
        rate = (
            100.0 * self.presented / self.expected
            if self.expected  # None o 0: sin porcentaje
            else None
        )
        return ParticipationCellResponse(
            expected=self.expected,
            presented=self.presented,
            missing=self.missing,
            outside=self.outside,
            rate=rate,
            status=status_of(rate),
        )


def stage_count(
    data: PeriodData, stage_key: str, program_id: str, presented_anywhere: set[str]
) -> _Count | None:
    """Una prueba de un programa. ``None`` si no hay filas ni nadie que debiera presentar."""
    records = [r for r in data.records[stage_key] if r.program_id == program_id]
    presented = [r for r in records if r.presented]
    if data.expected is None:
        return _Count(presented=len(presented)) if records else None
    expected = data.expected[stage_key].get(program_id, set())
    if not records and not expected:
        return None
    done = len(expected & presented_anywhere)
    in_program = {record_key(r) for r in presented}
    outside = len(in_program - expected - {None}) + sum(
        1 for r in presented if record_key(r) is None
    )
    return _Count(
        expected=len(expected),
        presented=done,
        missing=len(expected) - done,
        outside=outside,
    )


class ParticipationService:
    def __init__(self, progress: ProgramProgressService) -> None:
        self.progress = progress

    def _periods(self, db: Session, ese, corhuila, period: str | None):
        """Periodos con resultados y matriculados, el elegido y si hay resultados."""
        with_results = assessment_periods(ese, corhuila)
        with_enrollment = set(self.progress.enrollment_periods(db))
        periods = [p for p in with_results if p in with_enrollment]
        if period is None or period not in periods:
            period = periods[0] if periods else None
        return periods, period, with_results

    def overview(
        self,
        db: Session,
        period: str | None = None,
        scope: frozenset[str] | None = None,
    ) -> ParticipationResponse:
        ese, corhuila = self.progress.sources(db)
        periods, period, with_results = self._periods(db, ese, corhuila, period)
        if period is None:
            return ParticipationResponse(
                period=None, periods=[], scoped=scope is not None, has_results=bool(with_results),
                has_enrollment=False, goal=GOAL, critical=CRITICAL,
                stages=_stages(set()), programs=[], totals=_row(TOTAL_ID, _total_name(scope), {}),
                unmatched_enrollment=0, note=NOTE,
            )
        data = self.progress.period_data(db, period, ese, corhuila)
        presented_anywhere = {
            stage.key: {record_key(r) for r in data.records[stage.key] if r.presented} - {None}
            for stage in STAGES
        }
        totals: dict[str, _Count] = {}
        rows = []
        for program_id in period_program_ids(data, scope):
            counts: dict[str, _Count | None] = {}
            for stage in STAGES:
                if stage.key not in data.loaded:
                    continue  # A la espera: no suma.
                count = stage_count(data, stage.key, program_id, presented_anywhere[stage.key])
                counts[stage.key] = count
                if count is not None:
                    totals.setdefault(stage.key, _Count()).add(count)
            name = data.names.get(program_id) or catalog_name(db, program_id) or program_id
            rows.append(_row(program_id, name, counts))
        rows.sort(key=lambda row: (row.program_id == SIN_PROGRAMA_ID, normalized_key(row.name)))
        for stage in STAGES:
            if stage.key in data.loaded:
                totals.setdefault(stage.key, _Count())
        return ParticipationResponse(
            period=period,
            periods=periods,
            scoped=scope is not None,
            has_results=True,
            has_enrollment=data.expected is not None,
            goal=GOAL,
            critical=CRITICAL,
            stages=_stages(data.loaded),
            programs=rows,
            totals=_row(TOTAL_ID, _total_name(scope), totals),
            unmatched_enrollment=data.unmatched_enrollment if scope is None else 0,
            note=NOTE,
        )


    def missing(
        self,
        db: Session,
        period: str | None = None,
        test: str = "all",
        program_id: str | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = MISSING_PAGE_SIZE,
        scope: frozenset[str] | None = None,
    ) -> ParticipationMissingResponse:
        """Quiénes debían presentar y no lo hicieron, con su nombre (de matriculados).

        Una fila por estudiante y programa, con las pruebas que le faltan en el
        periodo. ``test`` deja una prueba (``M1``…), solo ESE (``ESE``) o todas
        (``all``); ``program_id``, un programa; ``search`` (3 letras o más),
        nombre o documento. Del archivo de matriculados solo salen el nombre, el
        documento, el programa y el semestre. Con alcance, solo sus programas.
        """
        if scope is not None and program_id is not None and program_id not in scope:
            raise NotFoundError("El programa no existe o no está en tu alcance.")
        stages = TESTS.get(test, TESTS["all"])
        ese, corhuila = self.progress.sources(db)
        _, period, _ = self._periods(db, ese, corhuila, period)
        empty = ParticipationMissingResponse(
            period=period, test=test, program_id=program_id, total=0, page=1,
            page_size=page_size, total_pages=1, ese=0, corhuila=0, programs=[], students=[],
        )
        if period is None:
            return empty
        data = self.progress.period_data(db, period, ese, corhuila)
        if data.expected is None:
            return empty
        keys = [key for key in stages if key in data.loaded]
        presented = {
            key: {record_key(r) for r in data.records[key] if r.presented} - {None} for key in keys
        }
        # (documento, programa) → pruebas que le faltan.
        missing: dict[tuple[str, str], list[str]] = {}
        for pid in period_program_ids(data, scope):
            for key in keys:
                for document in data.expected[key].get(pid, set()) - presented[key]:
                    missing.setdefault((document, pid), []).append(key)
        names = {
            pid: data.names.get(pid) or catalog_name(db, pid) or pid
            for pid in {pid for _, pid in missing}
        }
        programs = [
            ProgramOptionResponse(program_id=pid, name=name)
            for pid, name in sorted(names.items(), key=lambda item: normalized_key(item[1]))
        ]
        if program_id is not None:
            missing = {key: tests for key, tests in missing.items() if key[1] == program_id}
        ese_count = sum(1 for tests in missing.values() for key in tests if key in ESE_STAGES)
        corhuila_count = sum(1 for tests in missing.values() for key in tests if key == "CORHUILA")
        rows = self._students(db, period, missing, names, _traced(ese, corhuila))
        text = normalized_key(search or "")
        if len(text) >= MIN_QUERY:
            rows = [
                row for row in rows
                if text in normalized_key(f"{row.name} {row.document}")
            ]
        rows.sort(key=lambda row: (normalized_key(row.program), normalized_key(row.name), row.document))
        total_pages = max(1, -(-len(rows) // page_size))
        page = min(max(1, page), total_pages)
        return ParticipationMissingResponse(
            period=period,
            test=test,
            program_id=program_id,
            total=len(rows),
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            ese=ese_count,
            corhuila=corhuila_count,
            programs=programs,
            students=rows[(page - 1) * page_size : page * page_size],
        )

    @staticmethod
    def _students(
        db: Session,
        period: str,
        missing: dict[tuple[str, str], list[str]],
        names: dict[str, str],
        traced: set[str],
    ) -> list[ParticipationMissingStudentResponse]:
        """Nombre, documento y semestre de matriculados para cada (documento, programa)."""
        if not missing:
            return []
        program_keys = dict(
            db.execute(
                select(AcademicProgram.id, AcademicProgram.normalized_key).where(
                    AcademicProgram.id.in_({int(pid) for _, pid in missing if pid.isdigit()})
                )
            ).all()
        )
        rows = db.execute(
            select(
                EnrollmentRecord.document_key, EnrollmentRecord.program_key,
                EnrollmentRecord.document_type, EnrollmentRecord.document_number,
                EnrollmentRecord.first_names, EnrollmentRecord.last_names,
                EnrollmentRecord.semester,
            )
            .join(EnrollmentUpload, EnrollmentUpload.id == EnrollmentRecord.upload_id)
            .where(
                EnrollmentUpload.period == period,
                EnrollmentUpload.status == UPLOAD_ACTIVE,
                EnrollmentRecord.document_key.in_({document for document, _ in missing}),
            )
        ).all()
        by_key = {(row.document_key, row.program_key): row for row in rows}
        order = {stage.key: index for index, stage in enumerate(STAGES)}
        result = []
        for (document, pid), tests in missing.items():
            program_key = program_keys.get(int(pid)) if pid.isdigit() else None
            row = by_key.get((document, program_key))
            if row is None:
                continue
            name = " ".join(part for part in (row.first_names, row.last_names) if part) or "Sin nombre"
            result.append(ParticipationMissingStudentResponse(
                name=name,
                document_type=row.document_type,
                document=row.document_number,
                program_id=pid,
                program=names[pid],
                semester=row.semester,
                tests=sorted(tests, key=order.__getitem__),
                in_trace=document in traced,
            ))
        return result


def _row(program_id: str, name: str, counts: dict[str, "_Count | None"]) -> ParticipationRowResponse:
    total = _Count()
    for count in counts.values():
        if count is not None:
            total.add(count)
    ese = _Count()
    for key in ESE_STAGES:
        if counts.get(key) is not None:
            ese.add(counts[key])
    return ParticipationRowResponse(
        program_id=program_id,
        name=name,
        total=total.response(),
        ese=ese.response(),
        stages={
            key: count.response() if count is not None else None
            for key, count in counts.items()
        },
    )


def _total_name(scope: frozenset[str] | None) -> str:
    return "Total institucional" if scope is None else "Total de tus programas"


def _stages(loaded: set[str]) -> list[ParticipationStageResponse]:
    return [
        ParticipationStageResponse(
            key=stage.key,
            label=stage.label,
            semesters=stage.semesters_label,
            loaded=stage.key in loaded,
        )
        for stage in STAGES
    ]


def _traced(ese, corhuila) -> set[str]:
    """Documentos (SHA-256) de quienes están en algún archivo de ESE o CORHUILA."""
    datasets = ([ese] if ese is not None else []) + list(corhuila.values())
    return {
        key
        for dataset in datasets
        for record in dataset.records
        if record.student_id is not None and (key := record_key(record)) is not None
    }
