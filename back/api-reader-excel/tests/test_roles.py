"""Roles y permisos administrados desde la interfaz."""

import unittest

from sqlalchemy import select

from core.exceptions import ConflictError, InvalidDataError
from modules.audit.entities import DeletionRecord
from modules.security.catalog import SYSTEM_PERMISSIONS, SYSTEM_ROLES
from modules.security.dtos.requests.roles import (
    PermissionCreateRequest,
    PermissionUpdateRequest,
    RoleCreateRequest,
    RoleUpdateRequest,
)
from modules.security.entities import Permission, Role
from modules.security.entities.permission import PermissionCode as P
from modules.security.entities.role import RoleCode as R
from modules.security.services.role_service import RoleService, code_from_name
from tests.support import SUPERADMIN_ONLY, make_account, required_access, security_database
from tests.test_security_migrations import load_migration


class CatalogTests(unittest.TestCase):
    def test_migration_seeds_the_same_catalog(self) -> None:
        # La migración tiene su propia copia: si el catálogo cambia, hace
        # falta una migración nueva que lo lleve a las bases existentes.
        # 0015 y 0016 le dan Programas y Estudiantes al decano y al director de
        # programa; 0018 y 0019 agregan view_system y view_audit y se los dan
        # al superadmin; 0020 agrega view_participation y se lo da al superadmin,
        # al directivo y al director de currículo; 0021, al decano y al director
        # de programa.
        migration = load_migration("0014_roles_and_faculties.py")
        later = [
            load_migration("0015_scoped_programs.py"),
            load_migration("0016_scoped_students.py"),
            load_migration("0021_scoped_participation.py"),
        ]
        technical = [load_migration("0018_service_metrics.py"), load_migration("0019_audit_log.py")]
        participation = load_migration("0020_view_participation.py")
        seeded = {code: (name, description) for code, name, description in migration._PERMISSIONS}
        for module in [*technical, participation]:
            code, name, description = module._PERMISSION
            seeded[code] = (name, description)
        self.assertEqual(
            seeded,
            {code.value: value for code, value in SYSTEM_PERMISSIONS.items()},
        )
        self.assertEqual(
            {
                code: (
                    name, description, can_login,
                    set(granted)
                    | {m._PERMISSION for m in later if code in m._ROLES}
                    | ({m._PERMISSION[0] for m in technical} if code == "superadmin" else set())
                    | ({participation._PERMISSION[0]} if code in participation._ROLES else set()),
                )
                for code, name, description, can_login, granted in migration._ROLES
            },
            {
                code.value: (name, description, can_login, {p.value for p in granted})
                for code, (name, description, can_login, granted) in SYSTEM_ROLES.items()
            },
        )

    def test_codes_come_from_names(self) -> None:
        self.assertEqual(code_from_name("Coordinador de Bienestar", 30), "coordinador_de_bienestar")
        self.assertEqual(code_from_name("  Decano  Ñandú ", 30), "decano_nandu")
        with self.assertRaises(InvalidDataError):
            code_from_name("¿?", 30)


class RoleRouteTests(unittest.TestCase):
    def test_managing_needs_the_permission_and_recovery_is_superadmin_only(self) -> None:
        from modules.security.roles.routes import permissions_router, roles_router

        for router in (roles_router, permissions_router):
            for route in router.routes:
                with self.subTest(route=f"{sorted(route.methods)} {route.path}"):
                    admin_only = route.path.endswith(("/inactive", "/reactivate", "/permanent"))
                    expected = SUPERADMIN_ONLY if admin_only else P.MANAGE_ROLES
                    self.assertEqual(required_access(route), expected)


class RoleServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine, self.db = security_database()
        self.superadmin = make_account(self.db, "admin", R.SUPERADMIN)
        self.service = RoleService(self.db)

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def role(self, code: str) -> Role:
        return self.db.scalar(select(Role).where(Role.code == code))

    def permission(self, code: str) -> Permission:
        return self.db.scalar(select(Permission).where(Permission.code == code))

    def test_create_and_edit_a_role(self) -> None:
        view = self.permission(P.VIEW_RESULTS)
        created = self.service.create_role(
            RoleCreateRequest(name="Coordinador de bienestar", permission_ids=[view.id]),
            self.superadmin,
        )
        self.assertEqual(created.code, "coordinador_de_bienestar")
        self.assertFalse(created.is_system)
        self.assertEqual(created.permission_ids, [view.id])

        courses = self.permission(P.VIEW_COURSES)
        updated = self.service.update_role(
            created.id,
            RoleUpdateRequest(name="Bienestar", permission_ids=[courses.id]),
            self.superadmin,
        )
        self.assertEqual(updated.name, "Bienestar")
        self.assertEqual(updated.code, "coordinador_de_bienestar")
        self.assertEqual(updated.permission_ids, [courses.id])

        with self.assertRaises(ConflictError):
            self.service.create_role(
                RoleCreateRequest(name="Coordinador de bienestar"), self.superadmin
            )

    def test_superadmin_role_is_protected(self) -> None:
        superadmin = self.role(R.SUPERADMIN)
        with self.assertRaises(ConflictError):
            self.service.deactivate_role(superadmin.id, self.superadmin)
        with self.assertRaises(InvalidDataError):
            self.service.update_role(
                superadmin.id, RoleUpdateRequest(permission_ids=[]), self.superadmin
            )
        renamed = self.service.update_role(
            superadmin.id, RoleUpdateRequest(name="Administrador"), self.superadmin
        )
        self.assertEqual(renamed.name, "Administrador")

    def test_role_delete_is_two_steps_and_blocked_while_in_use(self) -> None:
        created = self.service.create_role(RoleCreateRequest(name="Auditor"), self.superadmin)
        make_account(self.db, "auditor", "auditor")

        with self.assertRaises(ConflictError):
            self.service.delete_role_permanently(created.id, self.superadmin)  # Activo.
        self.service.deactivate_role(created.id, self.superadmin)
        self.assertIn("auditor", [r.code for r in self.service.list_roles(active=False)])
        with self.assertRaises(ConflictError):
            self.service.delete_role_permanently(created.id, self.superadmin)  # Con cuentas.

    def test_reactivate_and_delete_permanently(self) -> None:
        created = self.service.create_role(RoleCreateRequest(name="Auditor"), self.superadmin)
        self.service.deactivate_role(created.id, self.superadmin)
        self.assertTrue(self.service.reactivate_role(created.id, self.superadmin).is_active)

        self.service.deactivate_role(created.id, self.superadmin)
        self.service.delete_role_permanently(created.id, self.superadmin)

        self.assertIsNone(self.role("auditor"))
        record = self.db.scalar(select(DeletionRecord))
        self.assertEqual((record.entity_type, record.label), ("role", "Auditor (auditor)"))

    def test_system_roles_are_never_deleted_permanently(self) -> None:
        decano = self.role(R.DECANO)
        self.service.deactivate_role(decano.id, self.superadmin)
        with self.assertRaises(ConflictError):
            self.service.delete_role_permanently(decano.id, self.superadmin)

    def test_system_permissions_cannot_be_deactivated_but_can_be_renamed(self) -> None:
        upload = self.permission(P.UPLOAD_EXCEL)
        with self.assertRaises(ConflictError):
            self.service.deactivate_permission(upload.id, self.superadmin)
        renamed = self.service.update_permission(
            upload.id, PermissionUpdateRequest(name="Cargar archivos"), self.superadmin
        )
        self.assertEqual((renamed.name, renamed.code), ("Cargar archivos", "upload_excel"))

    def test_custom_permission_lifecycle(self) -> None:
        created = self.service.create_permission(
            PermissionCreateRequest(name="Ver reportes"), self.superadmin
        )
        self.assertEqual(created.code, "ver_reportes")
        role = self.service.create_role(
            RoleCreateRequest(name="Auditor", permission_ids=[created.id]), self.superadmin
        )

        self.service.deactivate_permission(created.id, self.superadmin)
        with self.assertRaises(InvalidDataError):
            # Un permiso desactivado no se asigna.
            self.service.update_role(
                role.id, RoleUpdateRequest(permission_ids=[created.id]), self.superadmin
            )
        with self.assertRaises(ConflictError):
            # Sigue asignado al rol.
            self.service.delete_permission_permanently(created.id, self.superadmin)

        self.service.update_role(role.id, RoleUpdateRequest(permission_ids=[]), self.superadmin)
        self.service.delete_permission_permanently(created.id, self.superadmin)
        self.assertIsNone(self.permission("ver_reportes"))


if __name__ == "__main__":
    unittest.main()
