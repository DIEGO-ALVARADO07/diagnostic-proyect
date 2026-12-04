import unittest

from pydantic import SecretStr
from sqlalchemy import select

from core.exceptions import (
    AuthenticationError,
    ConflictError,
    ForbiddenError,
    InvalidDataError,
    NotFoundError,
)
from modules.audit.entities import DeletionRecord
from modules.excel.entities.academic import AcademicProgram
from modules.faculties.entities import Faculty
from modules.security.access import has_permission
from modules.security.dtos.requests.auth import LoginRequest
from modules.security.dtos.requests.users import (
    UserCreateRequest as UserCreate,
    UserUpdateRequest as UserUpdate,
)
from modules.security.entities import AccessToken, Account, Permission, Role
from modules.security.entities.permission import PermissionCode as P
from modules.security.entities.role import RoleCode as R
from modules.security.security import hash_password, verify_password
from modules.security.services.auth_service import AuthService
from modules.security.services.user_service import UserService
from tests.support import make_account, security_database

PASSWORD = "long-enough-password"


class PasswordSecurityTests(unittest.TestCase):
    def test_password_hash_verifies_only_the_original_password(self) -> None:
        password = "long-enough-test-password"
        password_hash = hash_password(password)

        self.assertNotIn(password, password_hash)
        self.assertTrue(verify_password(password, password_hash))
        self.assertFalse(verify_password("another-password", password_hash))
        self.assertFalse(verify_password(password, "invalid-hash"))


class EntityOrganizationTests(unittest.TestCase):
    def test_entities_live_in_the_entities_package(self) -> None:
        self.assertEqual(Account.__module__, "modules.security.entities.account")
        self.assertEqual(AccessToken.__module__, "modules.security.entities.access_token")
        self.assertEqual(Role.__module__, "modules.security.entities.role")
        self.assertEqual(Permission.__module__, "modules.security.entities.permission")


class _SecurityCase(unittest.TestCase):
    def setUp(self) -> None:
        self.engine, self.db = security_database()
        self.superadmin = make_account(self.db, "admin", R.SUPERADMIN)

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def role(self, code: str) -> Role:
        return self.db.scalar(select(Role).where(Role.code == code))


class RolePermissionTests(_SecurityCase):
    def test_superadmin_has_every_permission(self) -> None:
        for permission in P:
            with self.subTest(permission=permission):
                self.assertTrue(has_permission(self.db, self.superadmin, permission))

    def test_director_curriculo_keeps_the_instructor_permissions(self) -> None:
        director = make_account(self.db, "curriculo", R.DIRECTOR_CURRICULO)
        for permission in (P.VIEW_RESULTS, P.UPLOAD_EXCEL, P.MANAGE_COURSES, P.READ_USERS):
            self.assertTrue(has_permission(self.db, director, permission))
        for permission in (P.DELETE_USERS, P.MANAGE_IMPORTS, P.MANAGE_ROLES, P.MANAGE_ENROLLMENT):
            self.assertFalse(has_permission(self.db, director, permission))

    def test_directivo_only_reads(self) -> None:
        directivo = make_account(self.db, "rector", R.DIRECTIVO)
        for permission in (P.VIEW_RESULTS, P.VIEW_PROGRAMS, P.VIEW_COURSES, P.VIEW_HISTORY):
            self.assertTrue(has_permission(self.db, directivo, permission))
        for permission in (P.MANAGE_COURSES, P.UPLOAD_EXCEL, P.READ_USERS, P.MANAGE_IMPORTS):
            self.assertFalse(has_permission(self.db, directivo, permission))

    def test_scoped_roles_see_only_programs_and_students(self) -> None:
        # Trazabilidad y Estudiantes filtran por su alcance en la API.
        for code in (R.DECANO, R.DIRECTOR_PROGRAMA):
            account = make_account(self.db, code, code)
            with self.subTest(role=code):
                self.assertTrue(has_permission(self.db, account, P.VIEW_PROGRAMS))
                self.assertTrue(has_permission(self.db, account, P.VIEW_STUDENTS))
                self.assertTrue(has_permission(self.db, account, P.UPDATE_OWN_PROFILE))
                self.assertFalse(has_permission(self.db, account, P.VIEW_RESULTS))
                self.assertFalse(has_permission(self.db, account, P.VIEW_COURSES))

    def test_my_profile_lists_the_permissions_of_my_role(self) -> None:
        service = UserService(self.db)
        directivo = make_account(self.db, "rector", R.DIRECTIVO)

        permissions = service.read_my_profile(directivo).permissions
        self.assertIn(P.VIEW_HISTORY, permissions)
        self.assertNotIn(P.MANAGE_COURSES, permissions)
        self.assertEqual(
            set(service.read_my_profile(self.superadmin).permissions), {p.value for p in P}
        )

        self.role(R.DIRECTIVO).deactivate(self.superadmin.id)
        self.db.commit()
        self.assertEqual(service.read_my_profile(directivo).permissions, [])

    def test_deactivated_role_loses_its_permissions(self) -> None:
        director = make_account(self.db, "curriculo", R.DIRECTOR_CURRICULO)
        self.role(R.DIRECTOR_CURRICULO).deactivate(self.superadmin.id)
        self.db.commit()

        self.assertFalse(has_permission(self.db, director, P.VIEW_RESULTS))


class AuthServiceTests(_SecurityCase):
    def setUp(self) -> None:
        super().setUp()
        self.superadmin.password_hash = hash_password(PASSWORD)
        self.db.commit()
        self.service = AuthService(self.db)

    def test_login_returns_safe_user_dto_and_stores_only_token_hash(self) -> None:
        response = self.service.login(LoginRequest(username="ADMIN", password=PASSWORD))
        stored_token = self.db.scalar(select(AccessToken))

        self.assertIsNotNone(stored_token)
        self.assertNotEqual(stored_token.token_hash, response.access_token)
        self.assertNotIn("password_hash", response.user.model_dump())
        self.assertEqual(response.user.username, "admin")
        self.assertEqual(response.user.role_name, "Super administrador")

    def test_login_rejects_bad_credentials(self) -> None:
        with self.assertRaises(AuthenticationError):
            self.service.login(LoginRequest(username="admin", password="incorrect"))

    def test_student_role_cannot_log_in(self) -> None:
        make_account(self.db, "student", R.ESTUDIANTE, password_hash=hash_password(PASSWORD))

        with self.assertRaises(AuthenticationError):
            self.service.login(LoginRequest(username="student", password=PASSWORD))

    def test_account_with_a_deactivated_role_cannot_log_in(self) -> None:
        make_account(self.db, "rector", R.DIRECTIVO, password_hash=hash_password(PASSWORD))
        self.role(R.DIRECTIVO).deactivate(self.superadmin.id)
        self.db.commit()

        with self.assertRaises(AuthenticationError):
            self.service.login(LoginRequest(username="rector", password=PASSWORD))


class UserServiceTests(_SecurityCase):
    def setUp(self) -> None:
        super().setUp()
        self.curriculo = make_account(self.db, "curriculo", R.DIRECTOR_CURRICULO)
        self.rector = make_account(self.db, "rector", R.DIRECTIVO)
        self.sistemas = AcademicProgram(
            canonical_name="Ingeniería de Sistemas", raw_name_key="sistemas",
            normalized_key="ingenieria de sistemas", is_active=True,
        )
        self.software = AcademicProgram(
            canonical_name="Ingeniería de Software", raw_name_key="software",
            normalized_key="ingenieria de software", is_active=True,
        )
        self.ingenieria = Faculty(name="Ingeniería")
        self.db.add_all([self.sistemas, self.software, self.ingenieria])
        self.db.commit()
        self.service = UserService(self.db)

    def create(self, username: str, role: str, **scope) -> object:
        return self.service.create_user(
            UserCreate(
                username=username, email=f"{username}@example.com",
                full_name=username.title(), password=PASSWORD, role=role, **scope,
            ),
            self.superadmin,
        )

    # --- Crear con alcance -------------------------------------------------

    def test_only_superadmin_creates_accounts(self) -> None:
        with self.assertRaises(ForbiddenError):
            self.service.create_user(
                UserCreate(
                    username="new", email="new@example.com", full_name="New",
                    password=PASSWORD, role=R.DIRECTIVO,
                ),
                self.curriculo,
            )

    def test_decano_needs_a_faculty_and_no_programs(self) -> None:
        dean = self.create("decano", R.DECANO, faculty_ids=[self.ingenieria.id])
        self.assertEqual(dean.faculty_ids, [self.ingenieria.id])
        self.assertEqual(dean.role_name, "Decano")

        with self.assertRaises(InvalidDataError):
            self.create("decano2", R.DECANO)
        with self.assertRaises(InvalidDataError):
            self.create(
                "decano3", R.DECANO,
                faculty_ids=[self.ingenieria.id], program_ids=[self.sistemas.id],
            )

    def test_director_de_programa_can_have_several_programs(self) -> None:
        director = self.create(
            "director", R.DIRECTOR_PROGRAMA, program_ids=[self.software.id, self.sistemas.id]
        )
        self.assertEqual(sorted(director.program_ids), sorted([self.sistemas.id, self.software.id]))

        with self.assertRaises(InvalidDataError):
            self.create("director2", R.DIRECTOR_PROGRAMA)
        with self.assertRaises(InvalidDataError):
            self.create("director3", R.DIRECTOR_PROGRAMA, program_ids=[999])

    def test_other_roles_have_no_scope(self) -> None:
        with self.assertRaises(InvalidDataError):
            self.create("vice", R.DIRECTIVO, faculty_ids=[self.ingenieria.id])

    def test_cannot_assign_superadmin_or_unknown_or_inactive_roles(self) -> None:
        with self.assertRaises(ForbiddenError):
            self.create("boss", R.SUPERADMIN)
        with self.assertRaises(InvalidDataError):
            self.create("ghost", "no_existe")
        self.role(R.DIRECTIVO).deactivate(self.superadmin.id)
        self.db.commit()
        with self.assertRaises(InvalidDataError):
            self.create("vice", R.DIRECTIVO)

    def test_changing_role_clears_the_old_scope(self) -> None:
        dean = self.create("decano", R.DECANO, faculty_ids=[self.ingenieria.id])

        updated = self.service.update_user(dean.id, UserUpdate(role=R.DIRECTIVO), self.superadmin)

        self.assertEqual(updated.role, R.DIRECTIVO)
        self.assertEqual(updated.faculty_ids, [])

    # --- Ver y editar ------------------------------------------------------

    def test_director_curriculo_does_not_see_superadmins(self) -> None:
        listed = self.service.list_users(self.curriculo, 0, 50)
        self.assertNotIn("admin", [user.username for user in listed])
        with self.assertRaises(NotFoundError):
            self.service.read_user(self.superadmin.id, self.curriculo)

    def test_director_curriculo_edits_names_but_not_passwords_or_roles(self) -> None:
        updated = self.service.update_user(
            self.rector.id, UserUpdate(full_name="Rector General"), self.curriculo
        )
        self.assertEqual(updated.full_name, "Rector General")

        for change in (UserUpdate(username="otro"), UserUpdate(role=R.DECANO)):
            with self.subTest(change=change.model_dump(exclude_unset=True).keys()):
                with self.assertRaises(ForbiddenError):
                    self.service.update_user(self.rector.id, change, self.curriculo)

    def test_read_only_roles_edit_only_themselves(self) -> None:
        with self.assertRaises(ForbiddenError):
            self.service.read_user(self.curriculo.id, self.rector)
        with self.assertRaises(ForbiddenError):
            self.service.update_user(self.curriculo.id, UserUpdate(full_name="X"), self.rector)

        own = self.service.update_user(self.rector.id, UserUpdate(full_name="Yo"), self.rector)
        self.assertEqual(own.full_name, "Yo")
        with self.assertRaises(ForbiddenError):
            self.service.update_user(self.rector.id, UserUpdate(role=R.DIRECTOR_CURRICULO), self.rector)

    def test_user_response_does_not_expose_password_hash(self) -> None:
        response = self.service.read_my_profile(self.rector)

        self.assertNotIn("password_hash", response.model_dump())
        self.assertNotIn("password", response.model_dump())

    # --- Desactivar, reactivar y eliminar ----------------------------------

    def test_deactivate_then_reactivate(self) -> None:
        self.service.deactivate_user(self.rector.id, self.superadmin)
        self.db.refresh(self.rector)
        self.assertFalse(self.rector.is_active)
        self.assertEqual(self.rector.deactivated_by_user_id, self.superadmin.id)
        self.assertIn("rector", [u.username for u in self.service.list_inactive_users(0, 50)])

        reactivated = self.service.reactivate_user(self.rector.id, self.superadmin)
        self.assertTrue(reactivated.is_active)
        self.assertIsNone(reactivated.deactivated_at)

    def test_cannot_deactivate_or_delete_yourself(self) -> None:
        # Así siempre queda al menos un superadmin activo.
        with self.assertRaises(ConflictError):
            self.service.deactivate_user(self.superadmin.id, self.superadmin)
        other_admin = make_account(self.db, "admin2", R.SUPERADMIN)
        self.service.deactivate_user(self.superadmin.id, other_admin)
        self.service.reactivate_user(self.superadmin.id, self.superadmin)
        self.service.deactivate_user(other_admin.id, self.superadmin)
        with self.assertRaises(ConflictError):
            self.service.delete_user_permanently(other_admin.id, other_admin)

    def test_permanent_delete_needs_a_deactivated_account_and_is_logged(self) -> None:
        with self.assertRaises(ConflictError):
            self.service.delete_user_permanently(self.rector.id, self.superadmin)

        self.service.deactivate_user(self.rector.id, self.superadmin)
        self.service.delete_user_permanently(self.rector.id, self.superadmin)

        self.assertIsNone(self.db.get(Account, self.rector.id))
        record = self.db.scalar(select(DeletionRecord))
        self.assertEqual(record.entity_type, "account")
        self.assertIn("rector", record.label)
        self.assertEqual(record.deleted_by_user_id, self.superadmin.id)


if __name__ == "__main__":
    unittest.main()
