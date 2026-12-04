"""Dependencias de FastAPI: sesión actual y permisos de cada ruta.

Las rutas piden un **permiso** (``require_permission``), no una lista de roles.
Lo que es solo del superadmin (reactivar, eliminar permanentemente, crear
cuentas) usa ``require_superadmin``: no se puede delegar desde la interfaz.
"""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from core.db_session import DbSession
from core.exceptions import AuthenticationError, ForbiddenError
from core.orm import utcnow
from modules.security.access import has_any_permission, has_permission, is_superadmin
from modules.security.entities import AccessToken, Account
from modules.security.entities.permission import PermissionCode
from modules.security.repositories.account_repository import AccountRepository
from modules.security.repositories.token_repository import TokenRepository
from modules.security.security import hash_access_token

_bearer_scheme = HTTPBearer(auto_error=False)
BearerCredentials = Annotated[
    HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)
]

INVALID_SESSION = "Credenciales de acceso inválidas o vencidas."
FORBIDDEN = "No tienes permisos para realizar esta acción."


def get_current_token(
    credentials: BearerCredentials, db: DbSession
) -> AccessToken:
    if credentials is None:
        raise AuthenticationError(INVALID_SESSION)

    token = TokenRepository(db).get_active(
        hash_access_token(credentials.credentials), utcnow()
    )
    if token is None:
        raise AuthenticationError(INVALID_SESSION)
    return token


CurrentToken = Annotated[AccessToken, Depends(get_current_token)]


def can_log_in(account: Account) -> bool:
    """La cuenta y su rol están activos, y el rol permite iniciar sesión."""
    role = account.role_record
    return account.is_active and role is not None and role.is_active and role.can_login


def get_current_account(token: CurrentToken, db: DbSession, request: Request) -> Account:
    account = AccountRepository(db).get_active_by_id(token.user_id)
    if account is None or not can_log_in(account):
        raise AuthenticationError(INVALID_SESSION)
    # El middleware de consumo (modules/system) anota la petición con este rol.
    request.state.account_role = account.role
    return account


CurrentAccount = Annotated[Account, Depends(get_current_account)]


def require_permission(permission: PermissionCode) -> Callable[..., Account]:
    def dependency(account: CurrentAccount, db: DbSession) -> Account:
        if not has_permission(db, account, permission):
            raise ForbiddenError(FORBIDDEN)
        return account

    # Las pruebas leen qué permiso pide cada ruta.
    dependency.required_permission = permission
    return dependency


def require_any_permission(*permissions: PermissionCode) -> Callable[..., Account]:
    """La cuenta necesita al menos uno de los permisos."""

    def dependency(account: CurrentAccount, db: DbSession) -> Account:
        if not has_any_permission(db, account, permissions):
            raise ForbiddenError(FORBIDDEN)
        return account

    dependency.required_permissions = permissions
    return dependency


def require_superadmin(account: CurrentAccount) -> Account:
    if not is_superadmin(account):
        raise ForbiddenError(FORBIDDEN)
    return account
