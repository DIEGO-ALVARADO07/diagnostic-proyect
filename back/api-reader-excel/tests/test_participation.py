"""Participación por programa: debían presentar, presentaron, faltan y el %."""

import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from core.orm import Base
from modules.enrollment.entities import UPLOAD_ACTIVE, EnrollmentRecord, EnrollmentUpload
from modules.excel.entities.academic import AcademicProgram
from dataclasses import replace

from core.exceptions import NotFoundError
from modules.excel.services.participation_service import ParticipationService, status_of
from modules.security.catalog import SYSTEM_ROLES
from modules.security.entities.permission import PermissionCode
from modules.security.entities.role import RoleCode
from tests.support import find_route, required_access
from tests.test_program_progress import _Service, dataset, key, record


class StatusTests(unittest.TestCase):
    def test_goal_and_critical_threshold(self) -> None:
        self.assertEqual(status_of(80), "cumple")
        self.assertEqual(status_of(79.9), "en_riesgo")
        self.assertEqual(status_of(60), "en_riesgo")
        self.assertEqual(status_of(59.9), "critico")
        self.assertIsNone(status_of(None))


class _ParticipationData(unittest.TestCase):
    """Datos comunes: dos programas, matriculados de 2026-2 y ESE y CORHUILA."""

    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add_all([
            AcademicProgram(id=1, canonical_name="Programa 1", raw_name_key="p1", normalized_key="programa 1", is_active=True),
            AcademicProgram(id=2, canonical_name="Programa 2", raw_name_key="p2", normalized_key="programa 2", is_active=True),
        ])
        self.db.add(EnrollmentUpload(id="u1", period="2026-2", filename="m.xlsx", file_sha256="x", status=UPLOAD_ACTIVE))
        enrolled = [
            # Programa 1: a, b, c y d en semestre 1 (M1); f y g en semestre 5 (CORHUILA).
            ("a", "programa 1", 1), ("b", "programa 1", 1), ("c", "programa 1", 1),
            ("d", "programa 1", 1), ("f", "programa 1", 5), ("g", "programa 1", 5),
            # Programa 2: e en semestre 1; "a" también está en el programa 2 (doble programa).
            ("e", "programa 2", 1), ("a", "programa 2", 1),
            ("z", "sede nueva", 1),
        ]
        for row, (document, program, semester) in enumerate(enrolled):
            self.db.add(EnrollmentRecord(
                upload_id="u1", period="2026-2", source_row_number=row, program_name=program,
                program_key=program, semester=semester, document_number=document,
                document_key=key(document), search_text=document, document_type="CC",
                first_names=f"Nombre {document.upper()}", last_names="Apellido",
            ))
        self.db.commit()
        ese = dataset([
            record("a", "1"), record("b", "1"), record("c", "1"),
            replace(record("d", "1", presented=False), student_id=4),  # Está en Por estudiante.
            record("x", "1"),  # Presentó M1 sin estar en semestre 1: fuera del grupo.
            record("e", "2"),
            record("y", "1", period="2026-1", moment=2),
        ])
        corhuila = {"2026-2": dataset([
            record("f", "1", source="CORHUILA"),
            record("w", "sin-programa", source="CORHUILA"),
        ])}
        self.service = ParticipationService(_Service(ese, corhuila))

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def program(self, response, program_id):
        return next(row for row in response.programs if row.program_id == program_id)


class ParticipationServiceTests(_ParticipationData):

    def test_expected_presented_missing_and_rate_per_test(self) -> None:
        response = self.service.overview(self.db)

        self.assertEqual(response.period, "2026-2")
        self.assertTrue(response.has_enrollment)
        self.assertEqual((response.goal, response.critical), (80, 60))
        self.assertEqual(
            {s.key: s.loaded for s in response.stages},
            {"M1": True, "M2": False, "CORHUILA": True, "M3": False},
        )
        p1 = self.program(response, "1")
        m1 = p1.stages["M1"]
        # a, b y c presentaron; d no (el archivo lo marca); x presentó fuera del grupo.
        self.assertEqual((m1.expected, m1.presented, m1.missing, m1.outside), (4, 3, 1, 1))
        self.assertEqual((m1.rate, m1.status), (75, "en_riesgo"))
        corhuila = p1.stages["CORHUILA"]
        self.assertEqual((corhuila.expected, corhuila.presented, corhuila.rate), (2, 1, 50))
        self.assertEqual(corhuila.status, "critico")
        # M2 no tiene archivo en 2026-2: a la espera, no viene.
        self.assertNotIn("M2", p1.stages)
        # Todas: 4 de 6.
        self.assertEqual((p1.total.expected, p1.total.presented, p1.total.missing), (6, 4, 2))
        self.assertAlmostEqual(p1.total.rate, 66.67, places=2)
        # Solo ESE (M1, M2 y M3 con archivo): 3 de 4.
        self.assertEqual((p1.ese.expected, p1.ese.presented, p1.ese.missing), (4, 3, 1))

    def test_double_program_counts_in_both_and_in_the_total(self) -> None:
        response = self.service.overview(self.db)

        p2 = self.program(response, "2")
        # a presentó en el programa 1, pero también debía en el programa 2: cuenta.
        self.assertEqual((p2.stages["M1"].expected, p2.stages["M1"].presented), (2, 2))
        self.assertEqual(p2.total.status, "cumple")
        totals = response.totals
        self.assertEqual(totals.name, "Total institucional")
        self.assertEqual((totals.stages["M1"].expected, totals.stages["M1"].presented), (6, 5))
        self.assertEqual((totals.total.expected, totals.total.presented, totals.total.missing), (8, 6, 2))
        self.assertEqual(response.unmatched_enrollment, 1)

    def test_without_program_has_no_rate(self) -> None:
        response = self.service.overview(self.db)

        without = response.programs[-1]
        self.assertEqual(without.program_id, "sin-programa")
        cell = without.stages["CORHUILA"]
        self.assertEqual((cell.expected, cell.presented, cell.outside), (0, 0, 1))
        self.assertIsNone(cell.rate)

    def test_only_periods_with_enrollment_are_offered(self) -> None:
        # 2026-1 tiene ESE pero no matriculados: no se ofrece y sale el más reciente.
        response = self.service.overview(self.db, "2026-1")

        self.assertEqual(response.periods, ["2026-2"])
        self.assertEqual(response.period, "2026-2")
        self.assertTrue(response.has_enrollment)

    def test_results_without_any_enrollment_ask_for_it(self) -> None:
        self.db.query(EnrollmentRecord).delete()
        self.db.query(EnrollmentUpload).delete()
        self.db.commit()

        response = self.service.overview(self.db)

        self.assertIsNone(response.period)
        self.assertEqual(response.periods, [])
        self.assertTrue(response.has_results)
        self.assertEqual(response.programs, [])

    def test_scope_lists_only_the_programs_of_the_account(self) -> None:
        response = self.service.overview(self.db, scope=frozenset({"2"}))

        self.assertTrue(response.scoped)
        self.assertEqual([row.program_id for row in response.programs], ["2"])
        self.assertEqual(response.totals.name, "Total de tus programas")
        self.assertEqual(response.totals.total.expected, 2)
        self.assertEqual(response.unmatched_enrollment, 0)

    def test_scope_keeps_programs_without_data_and_never_without_program(self) -> None:
        # El programa 3 no tiene matriculados ni resultados: igual aparece, vacío.
        response = self.service.overview(self.db, scope=frozenset({"1", "3"}))

        self.assertEqual(sorted(row.program_id for row in response.programs), ["1", "3"])
        empty = self.program(response, "3")
        self.assertIsNone(empty.stages["M1"])
        self.assertEqual(empty.total.expected, None)
        self.assertEqual(response.totals.total.expected, 6)

    def test_without_scope_the_total_is_institutional(self) -> None:
        response = self.service.overview(self.db)

        self.assertFalse(response.scoped)
        self.assertEqual(response.totals.name, "Total institucional")

    def test_no_files_at_all(self) -> None:
        service = ParticipationService(_Service(None, {}))
        response = service.overview(self.db)

        self.assertIsNone(response.period)
        self.assertFalse(response.has_results)
        self.assertEqual(response.programs, [])
        self.assertIsNone(response.totals.total.rate)


class ParticipationMissingTests(_ParticipationData):
    """Quiénes faltan, con su nombre (de matriculados). Mismos datos de arriba."""

    def students(self, response):
        return [(row.document, row.program_id, row.tests) for row in response.students]

    def test_who_is_missing_in_every_test(self) -> None:
        response = self.service.missing(self.db)

        # Programa 1: d no presentó M1 y g no presentó CORHUILA. En el programa 2
        # nadie falta: "a" presentó en el programa 1 y eso vale para ambos.
        self.assertEqual(self.students(response), [("d", "1", ["M1"]), ("g", "1", ["CORHUILA"])])
        self.assertEqual((response.ese, response.corhuila, response.total), (1, 1, 2))
        d = response.students[0]
        self.assertEqual((d.name, d.document_type, d.semester, d.program), ("Nombre D Apellido", "CC", 1, "Programa 1"))
        self.assertTrue(d.in_trace)
        self.assertFalse(response.students[1].in_trace)
        self.assertEqual([p.program_id for p in response.programs], ["1"])

    def test_filter_by_test_program_and_search(self) -> None:
        self.assertEqual(self.students(self.service.missing(self.db, test="CORHUILA")), [("g", "1", ["CORHUILA"])])
        self.assertEqual(self.students(self.service.missing(self.db, test="ESE")), [("d", "1", ["M1"])])
        # M2 no tiene archivo en 2026-2: nadie falta.
        self.assertEqual(self.service.missing(self.db, test="M2").total, 0)
        other = self.service.missing(self.db, program_id="2")
        self.assertEqual((other.total, [p.program_id for p in other.programs]), (0, ["1"]))
        found = self.service.missing(self.db, search="nombre g")
        self.assertEqual(self.students(found), [("g", "1", ["CORHUILA"])])
        # La búsqueda no cambia los conteos por prueba.
        self.assertEqual((found.ese, found.corhuila), (1, 1))

    def test_pages_of_the_list(self) -> None:
        first = self.service.missing(self.db, page_size=1)
        last = self.service.missing(self.db, page=9, page_size=1)

        self.assertEqual((first.total_pages, self.students(first)), (2, [("d", "1", ["M1"])]))
        self.assertEqual((last.page, self.students(last)), (2, [("g", "1", ["CORHUILA"])]))

    def test_scope(self) -> None:
        self.assertEqual(self.service.missing(self.db, scope=frozenset({"2"})).total, 0)
        with self.assertRaises(NotFoundError):
            self.service.missing(self.db, program_id="1", scope=frozenset({"2"}))

    def test_without_enrollment_nobody_is_listed(self) -> None:
        self.db.query(EnrollmentRecord).delete()
        self.db.query(EnrollmentUpload).delete()
        self.db.commit()

        response = self.service.missing(self.db)
        self.assertIsNone(response.period)
        self.assertEqual(response.students, [])


class ParticipationAccessTests(unittest.TestCase):
    def test_routes_need_view_participation(self) -> None:
        from modules.excel.routes import router

        for path in ("/excel/dashboard/participation", "/excel/dashboard/participation/missing"):
            with self.subTest(path=path):
                route = find_route(router.routes, "GET", path)
                self.assertEqual(required_access(route), PermissionCode.VIEW_PARTICIPATION)

    def test_every_role_that_logs_in_has_it(self) -> None:
        # Decano y director de programa la ven con solo sus programas (0021).
        for role in (
            RoleCode.DIRECTIVO, RoleCode.DIRECTOR_CURRICULO,
            RoleCode.DECANO, RoleCode.DIRECTOR_PROGRAMA,
        ):
            with self.subTest(role=role):
                self.assertIn(PermissionCode.VIEW_PARTICIPATION, SYSTEM_ROLES[role][3])
        self.assertNotIn(PermissionCode.VIEW_PARTICIPATION, SYSTEM_ROLES[RoleCode.ESTUDIANTE][3])
