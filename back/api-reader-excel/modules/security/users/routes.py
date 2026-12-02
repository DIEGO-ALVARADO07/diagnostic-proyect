"""Cuentas de usuario.

Crear, desactivar, ver las desactivadas, reactivarlas y eliminarlas
permanentemente es solo del superadmin. Ver y editar a otros pide permisos
(``read_users``, ``update_users``); el servicio aplica las demás reglas.
"""

from fastapi import APIRouter, Depends, Query, status

from core.db_session import DbSession
from modules.security.dependencies import (
    CurrentAccount,
    require_permission,
    require_superadmin,
)
from modules.security.dtos.requests.users import (
    ProfileUpdateRequest,
    UserCreateRequest,
    UserUpdateRequest,
)
from modules.security.dtos.responses.users import MyProfileResponse, UserResponse
from modules.security.entities.permission import PermissionCode
from modules.security.services.user_service import UserService

_ADMIN = [Depends(require_superadmin)]

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "",
    response_model=list[UserResponse],
    dependencies=[Depends(require_permission(PermissionCode.READ_USERS))],
)
def list_users(
    account: CurrentAccount,
    db: DbSession,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[UserResponse]:
    return UserService(db).list_users(account, offset, limit)


@router.get("/inactive", response_model=list[UserResponse], dependencies=_ADMIN)
def list_inactive_users(
    db: DbSession,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[UserResponse]:
    return UserService(db).list_inactive_users(offset, limit)


@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=_ADMIN,
)
def create_user(
    payload: UserCreateRequest,
    account: CurrentAccount,
    db: DbSession,
) -> UserResponse:
    return UserService(db).create_user(payload, account)


@router.get("/me", response_model=MyProfileResponse)
def read_my_profile(account: CurrentAccount, db: DbSession) -> MyProfileResponse:
    """Mi cuenta y los permisos de mi rol."""
    return UserService(db).read_my_profile(account)


@router.patch("/me", response_model=MyProfileResponse)
def update_my_profile(
    payload: ProfileUpdateRequest,
    account: CurrentAccount,
    db: DbSession,
) -> MyProfileResponse:
    return UserService(db).update_my_profile(payload, account)


@router.get("/{user_id}", response_model=UserResponse)
def read_user(
    user_id: int, account: CurrentAccount, db: DbSession
) -> UserResponse:
    return UserService(db).read_user(user_id, account)


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    payload: UserUpdateRequest,
    account: CurrentAccount,
    db: DbSession,
) -> UserResponse:
    return UserService(db).update_user(user_id, payload, account)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=_ADMIN,
)
def deactivate_user(
    user_id: int,
    account: CurrentAccount,
    db: DbSession,
) -> None:
    """Eliminar = desactivar: la cuenta deja de entrar y se puede reactivar."""
    UserService(db).deactivate_user(user_id, account)


@router.post("/{user_id}/reactivate", response_model=UserResponse, dependencies=_ADMIN)
def reactivate_user(user_id: int, db: DbSession) -> UserResponse:
    return UserService(db).reactivate_user(user_id)


@router.delete(
    "/{user_id}/permanent",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=_ADMIN,
)
def delete_user_permanently(user_id: int, account: CurrentAccount, db: DbSession) -> None:
    """Borra la cuenta ya desactivada. Queda en el registro de eliminaciones."""
    UserService(db).delete_user_permanently(user_id, account)
