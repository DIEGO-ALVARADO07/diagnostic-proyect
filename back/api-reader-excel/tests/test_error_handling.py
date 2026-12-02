import asyncio
import json
import unittest

from app import app
from core.exceptions import (
    ApplicationError,
    AuthenticationError,
    ConflictError,
    DomainError,
    ForbiddenError,
    InvalidDataError,
    NotFoundError,
)
from modules.security.dependencies import get_current_token


def render(error: Exception):
    handler_type = DomainError if isinstance(error, DomainError) else ApplicationError
    return asyncio.run(app.exception_handlers[handler_type](None, error))


class DomainErrorHandlerTests(unittest.TestCase):
    """Los servicios lanzan errores del dominio; el manejador pone el código
    HTTP y conserva el formato ``{"detail": ...}``."""

    def test_each_domain_error_has_its_status(self) -> None:
        expected = {
            NotFoundError: 404,
            ConflictError: 409,
            ForbiddenError: 403,
            InvalidDataError: 422,
            AuthenticationError: 401,
        }
        for error_type, status in expected.items():
            with self.subTest(error=error_type.__name__):
                response = render(error_type("Mensaje"))
                self.assertEqual(response.status_code, status)
                self.assertEqual(json.loads(response.body), {"detail": "Mensaje"})

    def test_missing_credentials_keep_401_contract(self) -> None:
        with self.assertRaises(AuthenticationError) as context:
            get_current_token(None, db=None)

        response = render(context.exception)

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["www-authenticate"], "Bearer")
        self.assertEqual(
            json.loads(response.body),
            {"detail": "Credenciales de acceso inválidas o vencidas."},
        )

    def test_structured_detail_is_preserved(self) -> None:
        response = render(
            ApplicationError(422, {"message": "x", "available_sheets": ["A"]})
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(
            json.loads(response.body),
            {"detail": {"message": "x", "available_sheets": ["A"]}},
        )


if __name__ == "__main__":
    unittest.main()
