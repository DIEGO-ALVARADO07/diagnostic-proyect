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
- **Alcance:** con ``scope`` solo salen los programas de la cuenta.
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from modules.excel.dtos.responses.dashboard import (
    ParticipationCellResponse,
    ParticipationResponse,
    ParticipationRowResponse,
    ParticipationStageResponse,
)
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

    def overview(
        self,
        db: Session,
        period: str | None = None,
        scope: frozenset[str] | None = None,
    ) -> ParticipationResponse:
        ese, corhuila = self.progress.sources(db)
        with_results = assessment_periods(ese, corhuila)
        with_enrollment = set(self.progress.enrollment_periods(db))
        periods = [p for p in with_results if p in with_enrollment]
        if period is None or period not in periods:
            period = periods[0] if periods else None
        if period is None:
            return ParticipationResponse(
                period=None, periods=[], has_results=bool(with_results),
                has_enrollment=False, goal=GOAL, critical=CRITICAL,
                stages=_stages(set()), programs=[], totals=_row(TOTAL_ID, "Total", {}),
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
            has_results=True,
            has_enrollment=data.expected is not None,
            goal=GOAL,
            critical=CRITICAL,
            stages=_stages(data.loaded),
            programs=rows,
            totals=_row(TOTAL_ID, "Total institucional", totals),
            unmatched_enrollment=data.unmatched_enrollment if scope is None else 0,
            note=NOTE,
        )


def _row(program_id: str, name: str, counts: dict[str, "_Count | None"]) -> ParticipationRowResponse:
    total = _Count()
    for count in counts.values():
        if count is not None:
            total.add(count)
    return ParticipationRowResponse(
        program_id=program_id,
        name=name,
        total=total.response(),
        stages={
            key: count.response() if count is not None else None
            for key, count in counts.items()
        },
    )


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
