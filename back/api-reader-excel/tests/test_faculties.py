"""Facultades: el superadmin las crea, les asigna programas y las vincula a decanos."""

import unittest

from sqlalchemy import select

from core.exceptions import ConflictError, InvalidDataError
from modules.audit.entities import DeletionRecord
from modules.excel.entities.academic import AcademicProgram
from modules.faculties.dtos import FacultyCreateRequest, FacultyUpdateRequest
from modules.faculties.entities import Faculty, FacultyProgram
from modules.faculties.scope import program_scope
from modules.faculties.service import FacultyService
from modules.security.entities.permission import PermissionCode
from modules.security.entities.role import RoleCode
from tests.support import SUPERADMIN_ONLY, make_account, required_access, security_database


class FacultyRouteTests(unittest.TestCase):
    def test_managing_needs_the_permission_and_recovery_is_superadmin_only(self) -> None:
        from modules.faculties.routes import router

        for route in router.routes:
            with self.subTest(route=f"{sorted(route.methods)} {route.path}"):
                admin_only = route.path.endswith(("/inactive", "/reactivate", "/permanent"))
                expected = SUPERADMIN_ONLY if admin_only else PermissionCode.MANAGE_FACULTIES
                self.assertEqual(required_access(route), expected)


class FacultyServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine, self.db = security_database()
        self.superadmin = make_account(self.db, "admin", RoleCode.SUPERADMIN)
        self.programs = [
            AcademicProgram(
                canonical_name=name, raw_name_key=key, normalized_key=key, is_active=True
            )
            for name, key in (
                ("Ingeniería de Sistemas", "sistemas"),
                ("Ingeniería Ambiental", "ambiental"),
                ("Derecho", "derecho"),
            )
        ]
        self.db.add_all(self.programs)
        self.db.commit()
        self.sistemas, self.ambiental, self.derecho = (p.id for p in self.programs)
        self.service = FacultyService(self.db)

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def create(self, name: str, program_ids: list[int]):
        return self.service.create_faculty(
            FacultyCreateRequest(name=name, program_ids=program_ids), self.superadmin
        )

    def test_program_scope_by_role(self) -> None:
        ingenieria = self.create("Ingeniería", [self.sistemas, self.ambiental])
        ciencias = self.create("Ciencias", [self.derecho])
        decano = make_account(self.db, "decano", RoleCode.DECANO)
        decano.set_scope([ingenieria.id, ciencias.id], [])
        director = make_account(self.db, "director", RoleCode.DIRECTOR_PROGRAMA)
        director.set_scope([], [self.derecho])
        rector = make_account(self.db, "rector", RoleCode.DIRECTIVO)
        self.db.commit()

        self.assertEqual(
            program_scope(self.db, decano),
            {str(self.sistemas), str(self.ambiental), str(self.derecho)},
        )
        self.assertEqual(program_scope(self.db, director), {str(self.derecho)})
        self.assertIsNone(program_scope(self.db, rector))
        self.assertIsNone(program_scope(self.db, self.superadmin))

        # Una facultad desactivada deja de contar; sin facultades, ningún programa.
        self.service.deactivate_faculty(ciencias.id, self.superadmin)
        self.assertEqual(
            program_scope(self.db, decano), {str(self.sistemas), str(self.ambiental)}
        )
        sin_facultad = make_account(self.db, "otro", RoleCode.DECANO)
        self.assertEqual(program_scope(self.db, sin_facultad), frozenset())

    def test_create_with_programs(self) -> None:
        faculty = self.create("Ingeniería", [self.sistemas, self.ambiental])

        self.assertEqual(
            [p.name for p in faculty.programs],
            ["Ingeniería de Sistemas", "Ingeniería Ambiental"],
        )
        self.assertEqual(faculty.account_count, 0)

    def test_names_do_not_repeat(self) -> None:
        self.create("Ingeniería", [])
        with self.assertRaises(ConflictError):
            self.create("  ingeniería ", [])

    def test_a_program_belongs_to_one_faculty(self) -> None:
        self.create("Ingeniería", [self.sistemas])
        with self.assertRaises(ConflictError):
            self.create("Ciencias", [self.sistemas])
        with self.assertRaises(InvalidDataError):
            self.create("Ciencias", [999])

    def test_update_name_and_programs(self) -> None:
        faculty = self.create("Ingenieria", [self.sistemas])

        updated = self.service.update_faculty(
            faculty.id,
            FacultyUpdateRequest(name="Ingeniería", program_ids=[self.sistemas, self.ambiental]),
            self.superadmin,
        )
        self.assertEqual(updated.name, "Ingeniería")
        self.assertEqual(len(updated.programs), 2)

        trimmed = self.service.update_faculty(
            faculty.id, FacultyUpdateRequest(program_ids=[self.ambiental]), self.superadmin
        )
        self.assertEqual([p.id for p in trimmed.programs], [self.ambiental])

    def test_delete_is_two_steps_and_blocked_with_deans(self) -> None:
        faculty = self.create("Ingeniería", [self.sistemas])
        dean = make_account(self.db, "decano", RoleCode.DECANO)
        dean.set_scope([faculty.id], [])
        self.db.commit()

        with self.assertRaises(ConflictError):
            self.service.delete_faculty_permanently(faculty.id, self.superadmin)  # Activa.
        self.service.deactivate_faculty(faculty.id, self.superadmin)
        self.assertEqual(
            [f.name for f in self.service.list_faculties(active=False)], ["Ingeniería"]
        )
        with self.assertRaises(ConflictError):
            self.service.delete_faculty_permanently(faculty.id, self.superadmin)  # Con decano.

        dean.set_scope([], [])
        self.db.commit()
        self.service.delete_faculty_permanently(faculty.id, self.superadmin)

        self.assertIsNone(self.db.get(Faculty, faculty.id))
        self.assertIsNone(self.db.scalar(select(FacultyProgram)))
        self.assertEqual(self.db.scalar(select(DeletionRecord)).label, "Ingeniería")

    def test_reactivate(self) -> None:
        faculty = self.create("Ingeniería", [])
        self.service.deactivate_faculty(faculty.id, self.superadmin)
        with self.assertRaises(ConflictError):
            self.service.deactivate_faculty(faculty.id, self.superadmin)

        self.assertTrue(self.service.reactivate_faculty(faculty.id, self.superadmin).is_active)


if __name__ == "__main__":
    unittest.main()
