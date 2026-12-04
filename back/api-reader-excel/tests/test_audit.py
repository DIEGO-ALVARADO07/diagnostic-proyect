"""Roles, paso 5b: auditoría de quién hizo qué."""

import asyncio
import json
import re
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from pydantic import SecretStr
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from core.exceptions import AuthenticationError, ConflictError, InvalidDataError, NotFoundError
from core.orm import utcnow
from modules.audit import recorder
from modules.audit.catalog import ACTIONS, MODULES, RETENTION_DAYS
from modules.audit.entities import AuditEvent, DeletionRecord
from modules.audit.origin import (
    RequestOrigin,
    RequestOriginMiddleware,
    current_origin,
    origin_from_scope,
    parse_trusted,
    reset_origin,
    set_origin,
)
from modules.audit.recorder import record_event
from modules.audit.service import NO_ACCOUNT, AuditService, browser_summary
from modules.excel.entities.academic import AcademicProgram
from modules.faculties.dtos import FacultyCreateRequest, FacultyUpdateRequest
from modules.faculties.service import FacultyService
from modules.security.catalog import SYSTEM_ROLES
from modules.security.dtos.requests.auth import LoginRequest
from modules.security.dtos.requests.roles import RoleCreateRequest, RoleUpdateRequest
from modules.security.dtos.requests.users import (
    ProfileUpdateRequest,
    UserCreateRequest,
    UserUpdateRequest,
)
from modules.security.entities import AccessToken
from modules.security.entities.permission import Permission, PermissionCode
from modules.security.entities.role import RoleCode as R
from modules.security.security import hash_password
from modules.security.services import password_code_service as code_module
from modules.security.services.auth_service import AuthService
from modules.security.services.password_code_service import PasswordCodeService
from modules.security.services.role_service import RoleService
from modules.security.services.user_service import UserService
from tests.support import find_route, make_account, required_access, security_database

PASSWORD = "long-enough-password"
TRUSTED = parse_trusted("127.0.0.1,::1")
CURRICULO_NAME = SYSTEM_ROLES[R.DIRECTOR_CURRICULO][0]


def _scope(peer: str, **headers: str) -> dict:
    return {
        "type": "http",
        "client": (peer, 50000),
        "headers": [(key.lower().encode(), value.encode()) for key, value in headers.items()],
    }


class OriginTests(unittest.TestCase):
    def test_trusts_the_php_front_only(self) -> None:
        headers = {"X-Client-IP": "10.2.3.4", "X-Client-Agent": "Mozilla/5.0 Chrome/131", "User-Agent": "curl/8"}
        trusted = origin_from_scope(_scope("127.0.0.1", **headers), TRUSTED)
        self.assertEqual(trusted, RequestOrigin("10.2.3.4", "Mozilla/5.0 Chrome/131"))

        outsider = origin_from_scope(_scope("192.168.1.50", **headers), TRUSTED)
        self.assertEqual(outsider, RequestOrigin("192.168.1.50", "curl/8"))

    def test_a_bad_forwarded_ip_falls_back_to_the_peer(self) -> None:
        origin = origin_from_scope(_scope("127.0.0.1", **{"X-Client-IP": "no-es-ip"}), TRUSTED)
        self.assertEqual(origin.ip, "127.0.0.1")
        self.assertIsNone(origin.user_agent)

    def test_the_origin_reaches_code_running_in_a_thread(self) -> None:
        seen = []

        async def app(scope, receive, send):
            seen.append(await run_in_threadpool(current_origin))

        middleware = RequestOriginMiddleware(app, trusted_proxies="127.0.0.1")
        asyncio.run(middleware(_scope("127.0.0.1", **{"X-Client-IP": "10.9.9.9"}), None, None))
        self.assertEqual(seen[0].ip, "10.9.9.9")
        # Fuera de la petición vuelve el origen vacío.
        self.assertEqual(current_origin(), RequestOrigin())

    def test_browser_summary(self) -> None:
        chrome = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
        edge = chrome + " Edg/131.0"
        self.assertEqual(browser_summary(chrome), "Chrome en Windows")
        self.assertEqual(browser_summary(edge), "Edge en Windows")
        self.assertEqual(browser_summary("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) Safari/604.1"), "Safari en iPhone")
        self.assertIsNone(browser_summary(None))


class AuditDatabaseTest(unittest.TestCase):
    def setUp(self) -> None:
        self.engine, self.db = security_database()
        self.superadmin = make_account(
            self.db, "admin", R.SUPERADMIN, password_hash=hash_password(PASSWORD)
        )
        self.origin = set_origin(RequestOrigin("10.0.0.7", "Mozilla/5.0 (Windows NT 10.0) Chrome/131"))
        recorder._last_purge = None

    def tearDown(self) -> None:
        reset_origin(self.origin)
        self.db.close()
        self.engine.dispose()

    def events(self, action: str | None = None) -> list[AuditEvent]:
        query = select(AuditEvent).order_by(AuditEvent.id)
        if action is not None:
            query = query.where(AuditEvent.action == action)
        return list(self.db.scalars(query))

    def info(self, event: AuditEvent) -> dict[str, str]:
        return {item["field"]: item["value"] for item in (event.detail or {}).get("info", [])}

    def changes(self, event: AuditEvent) -> dict[str, tuple[str, str]]:
        return {
            item["field"]: (item["before"], item["after"])
            for item in (event.detail or {}).get("changes", [])
        }


class SessionAuditTests(AuditDatabaseTest):
    def login(self, username: str, password: str = PASSWORD):
        return AuthService(self.db).login(
            LoginRequest(username=username, password=SecretStr(password))
        )

    def test_login_and_logout(self) -> None:
        self.login("admin")
        token = self.db.scalar(select(AccessToken))
        AuthService(self.db).logout(token)

        login, logout = self.events()
        self.assertEqual((login.action, login.module, login.success), ("session.login", "session", True))
        self.assertEqual((login.actor_user_id, login.actor_name, login.actor_role), (self.superadmin.id, "Admin", "superadmin"))
        self.assertEqual((login.ip, login.user_agent[:11]), ("10.0.0.7", "Mozilla/5.0"))
        self.assertEqual(logout.action, "session.logout")

    def test_failed_logins_keep_the_reason_and_never_the_password(self) -> None:
        make_account(self.db, "viejo", R.DIRECTIVO, is_active=False, password_hash=hash_password(PASSWORD))
        for username, password in (("nadie", PASSWORD), ("admin", "otra-clave-larga"), ("viejo", PASSWORD)):
            with self.assertRaises(AuthenticationError):
                self.login(username, password)

        failed = self.events("session.login_failed")
        self.assertEqual(len(failed), 3)
        self.assertTrue(all(not event.success for event in failed))
        self.assertEqual([event.actor_name for event in failed], ["nadie", "admin", "viejo"])
        self.assertIsNone(failed[0].actor_user_id)
        self.assertEqual(failed[1].actor_user_id, self.superadmin.id)
        self.assertEqual(
            [self.info(event)["Motivo"] for event in failed],
            [
                "El usuario no existe",
                "Contraseña incorrecta",
                "La cuenta o su rol está desactivado, o el rol no inicia sesión",
            ],
        )
        stored = json.dumps([event.detail for event in failed])
        self.assertNotIn(PASSWORD, stored)
        self.assertNotIn("otra-clave-larga", stored)


class PasswordAuditTests(AuditDatabaseTest):
    def setUp(self) -> None:
        super().setUp()
        self.sent: list[str] = []
        sender = patch.object(code_module, "send_email", side_effect=lambda to, subject, body: self.sent.append(body))
        sender.start()
        self.addCleanup(sender.stop)
        self.rector = make_account(self.db, "rector", R.DIRECTIVO)
        self.service = PasswordCodeService(self.db)

    def code(self) -> str:
        return re.search(r"\b(\d{6})\b", self.sent[-1]).group(1)

    def test_own_change_and_mistakes_without_the_code(self) -> None:
        with self.assertRaises(NotFoundError):
            self.service.request_code("nadie@example.com")
        self.service.request_code("rector@example.com")
        good = self.code()
        wrong = "000000" if good != "000000" else "111111"
        with self.assertRaises(InvalidDataError):
            self.service.verify_code("rector@example.com", wrong)
        self.service.reset_password("rector@example.com", good, "una-clave-nueva-larga")

        unknown, requested, mistake, changed = self.events()
        self.assertEqual((unknown.action, unknown.success), ("password.code_request", False))
        self.assertEqual(self.info(unknown)["Correo escrito"], "nadie@example.com")
        self.assertEqual((requested.action, requested.actor_user_id), ("password.code_request", self.rector.id))
        self.assertTrue(self.info(requested)["Enviado a"].startswith("r"))
        self.assertNotIn("rector@", self.info(requested)["Enviado a"])
        self.assertEqual((mistake.action, mistake.success), ("password.code_check", False))
        self.assertEqual(self.info(mistake)["Motivo"], "Código incorrecto (intento 1 de 5)")
        self.assertEqual((changed.action, changed.target_id), ("password.change", str(self.rector.id)))

        stored = json.dumps([event.detail for event in self.events()])
        for secret in (good, wrong, "una-clave-nueva-larga"):
            self.assertNotIn(secret, stored)

    def test_the_superadmin_changing_another_account(self) -> None:
        self.service.request_code_for(self.rector.id, self.superadmin)
        self.service.reset_password_for(self.rector.id, self.code(), "una-clave-nueva-larga", self.superadmin)

        sent, changed = self.events()
        self.assertEqual((sent.action, sent.actor_user_id), ("password.code_request_for", self.superadmin.id))
        self.assertEqual((changed.action, changed.actor_user_id), ("password.change_for", self.superadmin.id))
        self.assertEqual(changed.target_label, "rector (Rector)")


class AccountAuditTests(AuditDatabaseTest):
    def setUp(self) -> None:
        super().setUp()
        self.program = AcademicProgram(
            canonical_name="Ingeniería de Sistemas", raw_name_key="sistemas",
            normalized_key="ingenieria de sistemas", is_active=True,
        )
        self.db.add(self.program)
        self.db.commit()
        self.service = UserService(self.db)

    def test_every_account_action_with_what_changed(self) -> None:
        created = self.service.create_user(
            UserCreateRequest(
                username="ana", email="ana@example.com", full_name="Ana Pérez",
                password=SecretStr(PASSWORD), role=R.DIRECTOR_CURRICULO,
            ),
            self.superadmin,
        )
        self.service.update_user(
            created.id,
            UserUpdateRequest(role=R.DIRECTOR_PROGRAMA, program_ids=[self.program.id], full_name="Ana P."),
            self.superadmin,
        )
        ana = self.service.accounts.get(created.id)
        self.service.update_my_profile(ProfileUpdateRequest(email="ana.p@example.com"), ana)
        self.service.deactivate_user(created.id, self.superadmin)
        self.service.reactivate_user(created.id, self.superadmin)
        self.service.deactivate_user(created.id, self.superadmin)
        self.service.delete_user_permanently(created.id, self.superadmin)

        actions = [event.action for event in self.events()]
        self.assertEqual(actions, [
            "user.create", "user.update", "user.profile", "user.deactivate",
            "user.reactivate", "user.deactivate", "user.delete",
        ])
        create, update, profile = self.events()[:3]
        self.assertEqual(create.target_label, "ana (Ana Pérez)")
        self.assertEqual(self.info(create)["Rol"], CURRICULO_NAME)
        self.assertNotIn(PASSWORD, json.dumps(create.detail))
        self.assertEqual(self.changes(update), {
            "Nombre": ("Ana Pérez", "Ana P."),
            "Rol": (CURRICULO_NAME, "Director de programa"),
            "Programas": ("—", "Ingeniería de Sistemas"),
        })
        self.assertEqual(profile.actor_user_id, created.id)
        self.assertEqual(self.changes(profile), {"Correo": ("ana@example.com", "ana.p@example.com")})
        # La eliminación va a los dos registros.
        self.assertEqual(self.db.scalar(select(DeletionRecord.label)), "ana (Ana P.)")

    def test_a_rejected_change_leaves_no_record(self) -> None:
        make_account(self.db, "rector", R.DIRECTIVO)
        other = make_account(self.db, "otro", R.DIRECTIVO)
        with self.assertRaises(ConflictError):
            self.service.update_user(other.id, UserUpdateRequest(email="rector@example.com"), self.superadmin)
        self.assertEqual(self.events(), [])


class CatalogAuditTests(AuditDatabaseTest):
    def test_role_update_lists_added_and_removed_permissions(self) -> None:
        service = RoleService(self.db)
        view = self.db.scalar(select(Permission).where(Permission.code == PermissionCode.VIEW_RESULTS))
        courses = self.db.scalar(select(Permission).where(Permission.code == PermissionCode.VIEW_COURSES))
        role = service.create_role(RoleCreateRequest(name="Bienestar", permission_ids=[view.id]), self.superadmin)
        service.update_role(
            role.id, RoleUpdateRequest(name="Bienestar U", permission_ids=[courses.id]), self.superadmin
        )

        create, update = self.events()
        self.assertEqual((create.action, create.target_label), ("role.create", "Bienestar (bienestar)"))
        self.assertEqual(self.changes(update), {"Nombre": ("Bienestar", "Bienestar U")})
        self.assertEqual(self.info(update), {
            "Permisos agregados": courses.name, "Permisos quitados": view.name,
        })

    def test_faculty_update_lists_added_and_removed_programs(self) -> None:
        programs = [
            AcademicProgram(canonical_name=name, raw_name_key=name, normalized_key=name, is_active=True)
            for name in ("Derecho", "Psicología")
        ]
        self.db.add_all(programs)
        self.db.commit()
        service = FacultyService(self.db)
        faculty = service.create_faculty(
            FacultyCreateRequest(name="Ciencias", program_ids=[programs[0].id]), self.superadmin
        )
        service.update_faculty(
            faculty.id, FacultyUpdateRequest(program_ids=[programs[1].id]), self.superadmin
        )
        create, update = self.events()
        self.assertEqual(self.info(create), {"Programas": "Derecho"})
        self.assertEqual(self.info(update), {
            "Programas agregados": "Psicología", "Programas quitados": "Derecho",
        })


class DataAuditTests(unittest.TestCase):
    """Importaciones y cursos, con la base de las pruebas del dashboard comparativo."""

    def setUp(self) -> None:
        from modules.courses.service import CourseService
        from tests import test_dashboard_compare

        self.base = test_dashboard_compare.CompareDashboardTests("test_empty_dashboard_without_imports")
        self.base.setUp()
        self.db = self.base.db
        self.admin = self.base.admin
        self.courses = CourseService(self.base.service.student_levels)

    def tearDown(self) -> None:
        self.base.tearDown()

    def test_imports_and_courses(self) -> None:
        ese = self.base._import_ese("2026-1")
        self.base._import_corhuila("2026-2")
        course = self.courses.create_course(
            self.db, self.admin, "Inglés básico", 1, "ingles", "Descripción.", "Metodología."
        )
        self.courses.enroll_level(self.db, course.id, self.admin)
        student = self.courses.course_students(self.db, course.id).students[0]
        self.courses.remove_student(self.db, course.id, student.student_id, self.admin)
        self.base.service.delete_import(self.db, ese.import_id, self.admin)
        self.base.service.restore_import(self.db, ese.import_id, self.admin)

        events = list(self.db.scalars(select(AuditEvent).order_by(AuditEvent.id)))
        self.assertEqual([event.action for event in events], [
            "import.upload", "import.upload", "course.create", "course.enroll",
            "course.remove_student", "import.delete", "import.restore",
        ])
        upload = {item["field"]: item["value"] for item in events[0].detail["info"]}
        self.assertEqual((events[0].target_label, upload["Fuente"], upload["Periodo"]), ("ese.xlsx", "ESE", "2026-1"))
        self.assertEqual(events[2].target_label, "Inglés básico (Nivel 1)")
        restored = {item["field"]: item["value"] for item in events[-1].detail["info"]}
        self.assertEqual(restored["Quedó como"], "activa")

    def test_an_unreadable_workbook_is_a_failed_upload(self) -> None:
        from core.exceptions import ApplicationError
        from modules.excel.dtos.requests.read_workbook import ReadWorkbookRequest

        with self.assertRaises(ApplicationError):
            self.base.service.import_workbook(
                ReadWorkbookRequest(filename="roto.xlsx", content=b"no es un excel"), self.admin, self.db
            )
        event = self.db.scalar(select(AuditEvent))
        self.assertEqual((event.action, event.success, event.target_label), ("import.upload", False, "roto.xlsx"))


class AuditQueryTests(AuditDatabaseTest):
    def add(self, code: str, minutes_ago: float, actor=None, **values) -> None:
        event = record_event(self.db, code, actor, **values)
        event.occurred_at = utcnow() - timedelta(minutes=minutes_ago)
        self.db.commit()

    def test_filters_text_and_pages(self) -> None:
        rector = make_account(self.db, "rector", R.DIRECTIVO)
        self.add("session.login", 30, self.superadmin)
        self.add("user.update", 20, self.superadmin, target_type="account", target_id=rector.id, target_label="rector (Rector)")
        self.add("session.login", 10, rector)
        self.add("session.login_failed", 5, None, actor_name="intruso", success=False)
        service = AuditService(self.db)

        everything = service.list_events()
        self.assertEqual(everything.total, 4)
        self.assertEqual(everything.items[0].action_label, ACTIONS["session.login_failed"].label)
        self.assertEqual(everything.items[0].occurred_at.tzinfo, timezone.utc)
        self.assertEqual(everything.items[1].actor_role_label, "Directivo")
        self.assertEqual(everything.items[1].browser, "Chrome en Windows")

        self.assertEqual(service.list_events(actor=str(rector.id)).total, 1)
        self.assertEqual(service.list_events(actor=NO_ACCOUNT).items[0].actor_name, "intruso")
        self.assertEqual(service.list_events(module="users").items[0].target_label, "rector (Rector)")
        self.assertEqual(service.list_events(action="session.login").total, 2)
        self.assertEqual(service.list_events(failed_only=True).total, 1)
        self.assertEqual(service.list_events(text="Rector").total, 2)
        since = datetime.now(timezone.utc) - timedelta(minutes=15)
        self.assertEqual(service.list_events(since=since).total, 2)
        self.assertEqual(service.list_events(until=since).total, 2)
        page = service.list_events(offset=3, limit=2)
        self.assertEqual((page.total, len(page.items)), (4, 1))

    def test_summary_with_failed_login_bursts(self) -> None:
        for minute in range(6):
            self.add("session.login_failed", 60 - minute, None, actor_name="admin", success=False)
        # Cuatro intentos de otro usuario, separados: no alcanzan a ser ráfaga.
        for minute in (200, 180, 160, 140):
            self.add("session.login_failed", minute, None, actor_name="rector", success=False)
        self.add("session.login", 2, self.superadmin)
        self.add("session.login", 60 * 24 * 3, self.superadmin)
        self.add("session.login", 60 * 24 * 10, self.superadmin)

        summary = AuditService(self.db).summary()
        self.assertEqual((summary.events_24h, summary.failed_24h, summary.failed_logins_24h), (11, 10, 10))
        self.assertEqual(summary.most_active_7d.name, "Admin")
        self.assertEqual(summary.most_active_7d.events, 2)
        self.assertEqual(
            [(burst.kind, burst.value, burst.attempts) for burst in summary.bursts],
            # La IP tiene 10 intentos en el día, pero 6 dentro de 15 minutos.
            [("ip", "10.0.0.7", 6), ("username", "admin", 6)],
        )
        self.assertEqual([option.key for option in summary.modules], list(MODULES))
        self.assertEqual([actor.name for actor in summary.actors], ["Admin", "Sin cuenta"])
        self.assertEqual(summary.retention_days, RETENTION_DAYS)

    def test_old_events_are_purged_once_a_day(self) -> None:
        self.add("session.login", 60 * 24 * (RETENTION_DAYS + 1), self.superadmin)
        recorder._last_purge = None
        self.add("session.login", 1, self.superadmin)
        self.assertEqual(len(self.events()), 1)


class AccessTests(unittest.TestCase):
    def test_both_routes_need_view_audit(self) -> None:
        from modules.audit.routes import router

        for path in ("/audit", "/audit/summary"):
            with self.subTest(path=path):
                self.assertEqual(
                    required_access(find_route(router.routes, "GET", path)), PermissionCode.VIEW_AUDIT
                )

    def test_only_the_superadmin_has_it(self) -> None:
        holders = {
            role for role, (_name, _description, _login, granted) in SYSTEM_ROLES.items()
            if PermissionCode.VIEW_AUDIT in granted
        }
        self.assertEqual(holders, {R.SUPERADMIN})

    def test_the_api_serves_both_routes(self) -> None:
        from app import app

        paths = app.openapi()["paths"]
        self.assertIn("/audit", paths)
        self.assertIn("/audit/summary", paths)
