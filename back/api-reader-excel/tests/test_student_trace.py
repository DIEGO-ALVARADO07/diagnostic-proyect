"""Trazabilidad por estudiante: sus pruebas, su semestre actual y sus etapas."""

import unittest
from dataclasses import replace

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from core.exceptions import NotFoundError
from core.orm import Base
from modules.enrollment.entities import UPLOAD_ACTIVE, EnrollmentRecord, EnrollmentUpload
from modules.excel.entities.academic import AcademicProgram
from modules.excel.services.student_trace_service import StudentTraceService, semester_number
from modules.security.entities.permission import PermissionCode
from tests.support import find_route, required_access
from tests.test_program_progress import _Service, dataset, key, record


def traced(document, student_id, program_id="1", **extra):
    semester = extra.pop("semester", None)
    return replace(
        record(document, program_id, **extra),
        student_id=student_id,
        name=f"Estudiante {document.upper()}",
        semester=semester,
    )


class StudentTraceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add_all([
            AcademicProgram(id=1, canonical_name="Programa 1", raw_name_key="p1", normalized_key="programa 1", is_active=True),
            AcademicProgram(id=2, canonical_name="Programa 2", raw_name_key="p2", normalized_key="programa 2", is_active=True),
        ])
        self.db.add(EnrollmentUpload(id="u1", period="2026-2", filename="m.xlsx", file_sha256="x", status=UPLOAD_ACTIVE))
        self.db.add_all([
            EnrollmentRecord(
                upload_id="u1", period="2026-2", source_row_number=1, program_name="Programa 1",
                program_key="programa 1", semester=5, document_number="ana",
                document_key=key("ana"), search_text="ana",
            ),
        ])
        self.db.commit()
        ese = dataset([
            # Ana: M1 en 2024-2 (el archivo trae el semestre) y M2 en 2026-1 sin semestre.
            traced("ana", 10, period="2024-2", moment=1, score=90, semester="SEMESTRE 1"),
            traced("ana", 10, period="2026-1", moment=2, score=120),
            # Beto: un M4 del histórico, y un M1 en que no presentó, en el programa 2.
            traced("beto", 20, "2", period="2024-1", moment=4, score=150),
            traced("beto", 20, "2", period="2025-1", moment=1, presented=False),
        ])
        corhuila = {"2026-2": dataset([traced("ana", 10, source="CORHUILA", score=200, semester="SEMESTRE 5")])}
        self.service = StudentTraceService(_Service(ese, corhuila))

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def test_semester_number(self) -> None:
        self.assertEqual(semester_number("SEMESTRE 6"), 6)
        self.assertIsNone(semester_number(None))

    def test_student_evaluations_in_order_with_their_moment_and_semester(self) -> None:
        trace = self.service.student(self.db, 10)

        self.assertEqual(
            [(e.period, e.label, e.semester, e.semester_source) for e in trace.evaluations],
            [
                ("2024-2", "ESE · Momento 1", 1, "archivo"),
                ("2026-1", "ESE · Momento 2", None, None),  # Sin semestre ni matriculados de 2026-1.
                ("2026-2", "CORHUILA", 5, "archivo"),
            ],
        )
        self.assertEqual(trace.evaluations[0].average, 90)
        self.assertEqual([c.score for c in trace.evaluations[2].competencies], [200] * 4)
        self.assertEqual((trace.current.period, trace.current.semester), ("2026-2", 5))
        self.assertEqual(trace.current.program_id, "1")

    def test_stages_follow_the_current_semester(self) -> None:
        trace = self.service.student(self.db, 10)
        # Semestre 5: M1, M2 y CORHUILA presentadas; M3 le toca más adelante (semestre 7).
        self.assertEqual(
            {s.key: s.status for s in trace.stages},
            {"M1": "presented", "M2": "presented", "CORHUILA": "presented", "M3": "upcoming"},
        )
        self.assertEqual(trace.next_stage, "ESE · Momento 3")

        beto = self.service.student(self.db, 20)
        # Sin matriculados no se sabe su semestre: lo que falta queda "sin registro".
        self.assertIsNone(beto.current)
        self.assertEqual(
            {s.key: s.status for s in beto.stages},
            {"M1": "not_presented", "M2": "missing", "CORHUILA": "missing", "M3": "missing"},
        )
        # El Momento 4 sale en la lista, sin ser etapa.
        self.assertEqual([e.stage for e in beto.evaluations], ["M4", "M1"])
        self.assertIsNone(beto.evaluations[1].average)

    def test_list_is_paginated_with_stages_and_filters(self) -> None:
        everyone = self.service.search(self.db)
        # Primero Ana (su prueba más reciente es de 2026-2), luego Beto (2025-1).
        self.assertEqual([i.student_id for i in everyone.items], [10, 20])
        self.assertEqual(everyone.periods, ["2026-2", "2026-1", "2025-1", "2024-2", "2024-1"])
        self.assertEqual((everyone.total, everyone.page, everyone.total_pages), (2, 1, 1))
        self.assertEqual([p.program_id for p in everyone.programs], ["1", "2"])
        ana = everyone.items[0]
        self.assertEqual((ana.current_period, ana.current_semester), ("2026-2", 5))
        self.assertEqual(
            [(s.key, s.status) for s in ana.stages],
            [("M1", "presented"), ("M2", "presented"), ("CORHUILA", "presented"), ("M3", "upcoming")],
        )
        self.assertEqual(ana.last_test, "CORHUILA · 2026-2")
        self.assertEqual(ana.tests, 3)

        # Páginas de 1: la segunda es Beto; una página de más se ajusta a la última.
        second = self.service.search(self.db, page=2, page_size=1)
        self.assertEqual(([i.student_id for i in second.items], second.total_pages), ([20], 2))
        self.assertEqual(self.service.search(self.db, page=9, page_size=1).page, 2)

        # Búsqueda de 3 letras o más; con menos, no filtra.
        self.assertEqual([i.student_id for i in self.service.search(self.db, "ANA").items], [10])
        self.assertEqual(self.service.search(self.db, "an").total, 2)
        self.assertEqual([i.student_id for i in self.service.search(self.db, program_id="2").items], [20])

        # Por año o periodo: los que tienen alguna prueba en él.
        self.assertEqual([i.student_id for i in self.service.search(self.db, year=2025).items], [20])
        self.assertEqual([i.student_id for i in self.service.search(self.db, year=2024).items], [10, 20])
        self.assertEqual([i.student_id for i in self.service.search(self.db, period="2026-1").items], [10])
        self.assertEqual(self.service.search(self.db, period="2023-1").total, 0)

    def test_filter_by_test_and_status(self) -> None:
        def ids(**filters):
            return [i.student_id for i in self.service.search(self.db, **filters).items]

        # Ana presentó M1; Beto tiene M1 marcado como "no presentó".
        self.assertEqual(ids(stage="M1", status="presented"), [10])
        self.assertEqual(ids(stage="M1", status="not_presented"), [20])
        # CORHUILA: Ana presentó; Beto no tiene registro y no se sabe su semestre.
        self.assertEqual(ids(stage="CORHUILA", status="not_presented"), [20])
        # M3: a Ana (semestre 5) todavía no le toca.
        self.assertEqual(ids(stage="M3", status="pending"), [10])
        # Sin etapa, el estado vale para cualquiera; sin estado, la etapa no filtra.
        self.assertEqual(ids(status="not_presented"), [20])
        self.assertEqual(ids(stage="M1"), [10, 20])
        # Se combina con los demás filtros.
        self.assertEqual(ids(stage="M1", status="presented", program_id="2"), [])

    def test_latest_tests_first_even_before_the_alphabet(self) -> None:
        # Aarón va primero por nombre, pero su única prueba es de 2024-1: queda al final.
        ese = dataset([
            traced("aaron", 30, period="2024-1", moment=3, score=100),
            traced("zoe", 40, period="2026-2", moment=1, score=100),
            traced("mia", 50, period="2026-1", moment=2, score=100),
        ])
        service = StudentTraceService(_Service(ese, {}))
        self.assertEqual([i.student_id for i in service.search(self.db).items], [40, 50, 30])

    def test_list_and_detail_respect_the_scope(self) -> None:
        scoped = frozenset({"2"})
        found = self.service.search(self.db, scope=scoped)
        self.assertEqual([i.student_id for i in found.items], [20])
        self.assertEqual([p.program_id for p in found.programs], ["2"])
        self.assertEqual(self.service.search(self.db, program_id="1", scope=scoped).total, 0)
        with self.assertRaises(NotFoundError):
            self.service.student(self.db, 10, scope=scoped)
        with self.assertRaises(NotFoundError):
            self.service.student(self.db, 999)


class StudentTraceRouteTests(unittest.TestCase):
    def test_trace_needs_view_programs(self) -> None:
        from modules.excel.routes import router

        for path in ("/excel/dashboard/trace/students", "/excel/dashboard/trace/students/{student_id}"):
            with self.subTest(path=path):
                self.assertEqual(
                    required_access(find_route(router.routes, "GET", path)), PermissionCode.VIEW_PROGRAMS
                )
