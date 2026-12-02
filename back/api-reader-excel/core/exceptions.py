"""Errores de la aplicación.

Los servicios lanzan **errores del dominio** (``NotFoundError``,
``ConflictError``…): dicen qué pasó, no con qué código HTTP se responde. El
manejador de ``app/__init__.py`` traduce cada tipo a su código y conserva el
formato de siempre, ``{"detail": ...}``.

``ApplicationError`` (con código HTTP) queda mientras los módulos que aún lo
usan pasan a los errores del dominio.
"""


class DomainError(Exception):
    """Base de los errores del dominio. ``detail`` es el mensaje para el usuario."""

    def __init__(self, detail: str | dict[str, object]) -> None:
        self.detail = detail
        super().__init__(str(detail))


class NotFoundError(DomainError):
    """El registro no existe, o quien pregunta no debe saber que existe."""


class ConflictError(DomainError):
    """La acción choca con el estado actual (duplicado, en uso, ya eliminado…)."""


class ForbiddenError(DomainError):
    """La cuenta no tiene permiso para esta acción."""


class InvalidDataError(DomainError):
    """Los datos enviados no cumplen una regla del negocio."""


class AuthenticationError(DomainError):
    """No hay sesión válida: credenciales incorrectas, vencidas o sin acceso."""


class ApplicationError(Exception):
    def __init__(
        self,
        status_code: int,
        detail: str | dict[str, object],
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status_code = status_code
        self.detail = detail
        self.headers = headers
        super().__init__(str(detail))
