"""Participación por programa: debían presentar, presentaron, faltan y el %."""

import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from core.orm import Base
from modules.enrollment.entities import UPLOAD_ACTIVE, EnrollmentRecord, EnrollmentUpload
from modules.excel.entities.academic import AcademicProgram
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


class ParticipationServiceTests(unittest.TestCase):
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
                document_key=key(document), search_text=document,
            ))
        self.db.commit()
        ese = dataset([
            record("a", "1"), record("b", "1"), record("c", "1"),
            record("d", "1", presented=False),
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

        self.assertEqual([row.program_id for row in response.programs], ["2"])
        self.assertEqual(response.totals.total.expected, 2)
        self.assertEqual(response.unmatched_enrollment, 0)

    def test_no_files_at_all(self) -> None:
        service = ParticipationService(_Service(None, {}))
        response = service.overview(self.db)

        self.assertIsNone(response.period)
        self.assertFalse(response.has_results)
        self.assertEqual(response.programs, [])
        self.assertIsNone(response.totals.total.rate)


class ParticipationAccessTests(unittest.TestCase):
    def test_route_needs_view_participation(self) -> None:
        from modules.excel.routes import router

        route = find_route(router.routes, "GET", "/excel/dashboard/participation")
        self.assertEqual(required_access(route), PermissionCode.VIEW_PARTICIPATION)

    def test_directivo_and_director_curriculo_have_it_and_deans_do_not(self) -> None:
        def granted(role):
            return PermissionCode.VIEW_PARTICIPATION in SYSTEM_ROLES[role][3]

        self.assertTrue(granted(RoleCode.DIRECTIVO))
        self.assertTrue(granted(RoleCode.DIRECTOR_CURRICULO))
        self.assertFalse(granted(RoleCode.DECANO))
        self.assertFalse(granted(RoleCode.DIRECTOR_PROGRAMA))
