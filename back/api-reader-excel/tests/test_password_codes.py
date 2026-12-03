"""Cambiar la contraseña con un código enviado al correo registrado."""

import re
import unittest
from datetime import timedelta
from unittest.mock import patch

from pydantic import SecretStr, ValidationError
from sqlalchemy import func, select

from core.exceptions import ForbiddenError, InvalidDataError, NotFoundError
from core.orm import utcnow
from modules.security.dtos.requests.users import (
    ProfileUpdateRequest,
    UserUpdateRequest,
)
from modules.security.entities import AccessToken, PasswordCode
from modules.security.entities.role import RoleCode as R
from modules.security.security import verify_password
from modules.security.services import password_code_service as service_module
from modules.security.services.password_code_service import (
    MAX_ATTEMPTS,
    UNKNOWN_EMAIL,
    PasswordCodeService,
)
from modules.security.services.user_service import UserService
from tests.support import find_route, make_account, required_access, security_database

NEW_PASSWORD = "una-clave-nueva-segura"


class PasswordCodeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine, self.db = security_database()
        self.account = make_account(self.db, "laura", R.DIRECTIVO)
        self.service = PasswordCodeService(self.db)
        self.sent: list[tuple[str, str]] = []
        sender = patch.object(service_module, "send_email", side_effect=self._capture)
        sender.start()
        self.addCleanup(sender.stop)

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def _capture(self, to: str, subject: str, body: str) -> None:
        self.sent.append((to, body))

    def _code(self) -> str:
        return re.search(r"\b(\d{6})\b", self.sent[-1][1]).group(1)

    def _codes(self) -> int:
        return self.db.scalar(select(func.count()).select_from(PasswordCode))

    def test_unknown_or_inactive_email_is_rejected_and_nothing_is_sent(self) -> None:
        with self.assertRaises(NotFoundError) as error:
            self.service.request_code("nadie@example.com")
        self.assertEqual(error.exception.detail, UNKNOWN_EMAIL)
        self.account.is_active = False
        self.db.commit()
        with self.assertRaises(NotFoundError):
            self.service.request_code("laura@example.com")
        self.assertEqual((self.sent, self._codes()), ([], 0))

    def test_code_is_mailed_and_only_its_hash_is_stored(self) -> None:
        self.assertIn("l***@example.com", self.service.request_code("  LAURA@example.com "))
        self.assertEqual(self.sent[0][0], "laura@example.com")
        code = self._code()
        stored = self.db.scalar(select(PasswordCode))
        self.assertNotEqual(stored.code_hash, code)
        self.assertNotIn(code, stored.code_hash)

    def test_no_new_code_within_a_minute_and_a_new_one_cancels_the_old(self) -> None:
        self.service.request_code("laura@example.com")
        first = self._code()
        self.assertIn("hace menos de un minuto", self.service.request_code("laura@example.com"))
        self.assertEqual((len(self.sent), self._codes()), (1, 1))

        # Un minuto después sí sale otro, y el anterior deja de servir.
        old = self.db.scalar(select(PasswordCode))
        old.created_at = utcnow() - timedelta(minutes=2)
        self.db.commit()
        self.service.request_code("laura@example.com")
        self.assertEqual(len(self.sent), 2)
        with self.assertRaises(InvalidDataError):
            self.service.verify_code("laura@example.com", first)
        self.service.verify_code("laura@example.com", self._code())

    def test_reset_changes_the_password_spends_the_code_and_closes_sessions(self) -> None:
        self.db.add(AccessToken(user_id=self.account.id, token_hash="x" * 64, expires_at=utcnow() + timedelta(hours=1)))
        self.db.commit()
        self.service.request_code("laura@example.com")
        code = self._code()

        self.service.verify_code("laura@example.com", code)  # No lo gasta.
        self.service.reset_password("laura@example.com", code, NEW_PASSWORD)

        self.db.refresh(self.account)
        self.assertTrue(verify_password(NEW_PASSWORD, self.account.password_hash))
        self.assertTrue(all(token.revoked for token in self.db.scalars(select(AccessToken))))
        with self.assertRaises(InvalidDataError):
            self.service.reset_password("laura@example.com", code, NEW_PASSWORD)

    def test_wrong_codes_count_and_expired_codes_fail(self) -> None:
        self.service.request_code("laura@example.com")
        code = self._code()
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(MAX_ATTEMPTS):
            with self.assertRaises(InvalidDataError):
                self.service.verify_code("laura@example.com", wrong)
        # Con los intentos agotados, ni el código bueno sirve.
        with self.assertRaises(InvalidDataError):
            self.service.verify_code("laura@example.com", code)

        entry = self.db.scalar(select(PasswordCode))
        entry.attempts = 0
        entry.expires_at = utcnow() - timedelta(minutes=1)
        self.db.commit()
        with self.assertRaises(InvalidDataError):
            self.service.verify_code("laura@example.com", code)


class OwnPasswordTests(unittest.TestCase):
    """Nadie cambia su propia contraseña desde la aplicación sin código."""

    def setUp(self) -> None:
        self.engine, self.db = security_database()
        self.superadmin = make_account(self.db, "admin", R.SUPERADMIN)
        self.other = make_account(self.db, "laura", R.DIRECTIVO)
        self.users = UserService(self.db)

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def test_my_profile_does_not_take_a_password(self) -> None:
        with self.assertRaises(ValidationError):
            ProfileUpdateRequest(password="una-clave-cualquiera")

    def test_editing_an_account_does_not_take_a_password(self) -> None:
        with self.assertRaises(ValidationError):
            UserUpdateRequest(password=SecretStr(NEW_PASSWORD))

    def test_superadmin_changes_another_password_only_with_its_code(self) -> None:
        sent: list[str] = []
        codes = PasswordCodeService(self.db)
        with patch.object(service_module, "send_email", side_effect=lambda to, subject, body: sent.append((to, body))):
            message = codes.request_code_for(self.other.id, self.superadmin)
        self.assertIn("l***@example.com", message)
        self.assertEqual(sent[0][0], "laura@example.com")
        code = re.search(r"\b(\d{6})\b", sent[0][1]).group(1)

        with self.assertRaises(InvalidDataError):
            codes.verify_code_for(self.other.id, "000000" if code != "000000" else "111111", self.superadmin)
        codes.verify_code_for(self.other.id, code, self.superadmin)
        codes.reset_password_for(self.other.id, code, NEW_PASSWORD, self.superadmin)
        self.db.refresh(self.other)
        self.assertTrue(verify_password(NEW_PASSWORD, self.other.password_hash))

        # La propia no: va por Mi perfil.
        with self.assertRaises(ForbiddenError):
            codes.request_code_for(self.superadmin.id, self.superadmin)

    def test_password_routes_are_public_and_the_admin_ones_superadmin_only(self) -> None:
        from modules.security.routes import router
        from modules.security.users.routes import router as users_router
        from tests.support import SUPERADMIN_ONLY

        for path in ("/auth/password/code", "/auth/password/verify", "/auth/password/reset"):
            with self.subTest(path=path):
                self.assertIsNone(required_access(find_route(router.routes, "POST", path)))
        for path in ("/users/{user_id}/password/code", "/users/{user_id}/password/verify", "/users/{user_id}/password/reset"):
            with self.subTest(path=path):
                self.assertEqual(required_access(find_route(users_router.routes, "POST", path)), SUPERADMIN_ONLY)
