"""Progreso por programa: etapas M1 → M2 → CORHUILA → M3 y promedio estricto."""

import unittest
from hashlib import sha256
from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from core.exceptions import NotFoundError
from core.orm import Base
from modules.enrollment.entities import UPLOAD_ACTIVE, EnrollmentRecord, EnrollmentUpload
from modules.excel.entities.academic import AcademicProgram
from modules.excel.entities.dashboard import DashboardRecord
from modules.excel.services.program_progress_service import (
    ProgramProgressService,
    stage_cell,
)
from modules.security.entities.permission import PermissionCode
from tests.support import find_route, required_access

SCORES = ("lectura_critica", "razonamiento_cuantitativo", "competencias_ciudadanas", "ingles")


def record(document, program_id, *, period="2026-2", moment=1, source="ESE", score=100.0, presented=True):
    return DashboardRecord(
        source_row_number=1,
        document=document,
        name=f"Estudiante {document}",
        email=None,
        program_id=program_id,
        program_name=f"Programa {program_id}",
        scores={key: (score if presented else None) for key in SCORES},
        global_score=None,
        moment=None,
        test_type=None,
        semester=None,
        year=int(period[:4]),
        simulation="",
        group=None,
        presented=presented,
        levels={},
        ent=None,
        period=period,
        moment_number=moment if source == "ESE" else None,
        source=source,
    )


def key(document: str) -> str:
    return sha256(document.encode("utf-8")).hexdigest()


class StageCellTests(unittest.TestCase):
    def test_strict_average_counts_the_missing_as_zero(self) -> None:
        records = [record("a", "1"), record("d", "1", presented=False)]
        # a presentó; b y c debían y no presentaron; d está en el archivo sin presentar.
        cell = stage_cell(records, {key("a"), key("b"), key("c")}, {key("a")})

        self.assertEqual((cell.presented, cell.not_presented, cell.expected, cell.absent), (1, 1, 3, 3))
        self.assertEqual(cell.average, 100)
        self.assertEqual(cell.strict_average, 25)

    def test_who_presented_in_another_program_is_not_absent(self) -> None:
        cell = stage_cell([record("a", "1")], {key("a"), key("b")}, {key("a"), key("b")})
        self.assertEqual(cell.absent, 0)
        self.assertEqual(cell.strict_average, 100)

    def test_without_enrollment_there_is_no_strict_average(self) -> None:
        cell = stage_cell([record("a", "1")], None, {key("a")})
        self.assertIsNone(cell.expected)
        self.assertIsNone(cell.strict_average)
        self.assertEqual(cell.average, 100)

    def test_nobody_expected_and_no_rows_is_empty(self) -> None:
        self.assertIsNone(stage_cell([], set(), set()))
        # Debían presentar, pero no hay filas: el estricto es 0.
        self.assertEqual(stage_cell([], {key("a")}, set()).strict_average, 0)


class _Service(ProgramProgressService):
    """Sin Excel: los datos de ESE y CORHUILA vienen armados en la prueba."""

    def __init__(self, ese, corhuila) -> None:
        super().__init__(persistence=None, loader=None)
        self._data = (ese, corhuila)

    def _sources(self, db):
        return self._data


def dataset(records):
    return SimpleNamespace(
        records=records, program_names={r.program_id: r.program_name for r in records}
    )


class ProgramProgressServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add_all([
            AcademicProgram(id=1, canonical_name="Programa 1", raw_name_key="p1", normalized_key="programa 1", is_active=True),
            AcademicProgram(id=2, canonical_name="Programa 2", raw_name_key="p2", normalized_key="programa 2", is_active=True),
        ])
        upload = EnrollmentUpload(id="u1", period="2026-2", filename="m.xlsx", file_sha256="x", status=UPLOAD_ACTIVE)
        self.db.add(upload)
        for row, (document, program, semester) in enumerate([
            ("a", "programa 1", 1), ("b", "programa 1", 1), ("c", "programa 1", 5),
            ("e", "programa 2", 1), ("z", "sede nueva", 1),
        ]):
            self.db.add(EnrollmentRecord(
                upload_id="u1", period="2026-2", source_row_number=row, program_name=program,
                program_key=program, semester=semester, document_number=document,
                document_key=key(document), search_text=document,
            ))
        self.db.commit()
        ese = dataset([
            record("a", "1"), record("e", "2", score=80),
            record("x", "1", period="2026-1", moment=2, score=90),
        ])
        corhuila = {"2026-2": dataset([record("c", "1", source="CORHUILA", score=200)])}
        self.service = _Service(ese, corhuila)

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def test_latest_period_with_stages_and_strict_average(self) -> None:
        response = self.service.overview(self.db)

        self.assertEqual(response.period, "2026-2")
        self.assertEqual(response.periods, ["2026-2", "2026-1"])
        self.assertTrue(response.has_enrollment)
        self.assertEqual(
            {s.key: s.loaded for s in response.stages},
            {"M1": True, "M2": False, "CORHUILA": True, "M3": False},
        )
        # "sede nueva" no está en el catálogo: se cuenta aparte.
        self.assertEqual(response.unmatched_enrollment, 1)
        program = next(row for row in response.programs if row.program_id == "1")
        # M1: a presentó, b (semestre 1) no → 100 × 1 / 2.
        self.assertEqual((program.stages["M1"].presented, program.stages["M1"].absent), (1, 1))
        self.assertEqual(program.stages["M1"].strict_average, 50)
        self.assertEqual(program.stages["CORHUILA"].strict_average, 200)
        # M2 no tiene archivo en 2026-2: la llave no viene ("a la espera").
        self.assertNotIn("M2", program.stages)

    def test_period_without_enrollment_has_no_strict_average(self) -> None:
        response = self.service.overview(self.db, "2026-1")

        self.assertFalse(response.has_enrollment)
        program = next(row for row in response.programs if row.program_id == "1")
        self.assertIsNone(program.stages["M2"].strict_average)
        self.assertEqual(program.stages["M2"].average, 90)
        self.assertNotIn("M1", program.stages)  # En 2026-1 no hay filas de M1: a la espera.
        # Sin matriculados ni filas, el programa 2 no aparece en 2026-1.
        self.assertEqual([row.program_id for row in response.programs], ["1"])

    def test_scope_lists_all_the_programs_of_the_account(self) -> None:
        response = self.service.overview(self.db, scope=frozenset({"2"}))

        self.assertEqual([row.program_id for row in response.programs], ["2"])
        self.assertEqual([p.name for p in response.scope_programs], ["Programa 2"])
        self.assertEqual(response.unmatched_enrollment, 0)

    def test_history_goes_from_oldest_to_latest_and_respects_scope(self) -> None:
        history = self.service.history(self.db, "1")

        self.assertEqual([p.period for p in history.periods], ["2026-1", "2026-2"])
        self.assertEqual(history.periods[0].loaded, ["M2"])
        self.assertEqual(history.periods[1].stages["M1"].strict_average, 50)
        with self.assertRaises(NotFoundError):
            self.service.history(self.db, "1", scope=frozenset({"2"}))


class ProgramProgressRouteTests(unittest.TestCase):
    def test_progress_needs_view_programs(self) -> None:
        from modules.excel.routes import router

        for path in ("/excel/dashboard/progress", "/excel/dashboard/progress/{program_id}"):
            with self.subTest(path=path):
                route = find_route(router.routes, "GET", path)
                self.assertEqual(required_access(route), PermissionCode.VIEW_PROGRAMS)
