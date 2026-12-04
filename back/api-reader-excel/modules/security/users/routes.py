"""Cuentas de usuario.

Crear, desactivar, ver las desactivadas, reactivarlas y eliminarlas
permanentemente es solo del superadmin. Ver y editar a otros pide permisos
(``read_users``, ``update_users``); el servicio aplica las demás reglas.
"""

from fastapi import APIRouter, Depends, Query, Response, status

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
from modules.security.dtos.requests.auth import CodeRequest, CodeResetRequest
from modules.security.dtos.responses.auth import MessageResponse
from modules.security.dtos.responses.users import MyProfileResponse, UserResponse
from modules.security.entities.permission import PermissionCode
from modules.security.services.password_code_service import PasswordCodeService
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


# --- Contraseña de otra cuenta: solo con el código que le llega a esa persona ---


@router.post(
    "/{user_id}/password/code",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=_ADMIN,
)
def send_user_password_code(
    user_id: int, account: CurrentAccount, db: DbSession
) -> MessageResponse:
    """Envía el código al correo de la cuenta; la persona se lo dicta al superadmin."""
    return MessageResponse(message=PasswordCodeService(db).request_code_for(user_id, account))


@router.post("/{user_id}/password/verify", response_model=MessageResponse, dependencies=_ADMIN)
def verify_user_password_code(
    user_id: int, payload: CodeRequest, account: CurrentAccount, db: DbSession
) -> MessageResponse:
    """Confirma el código sin gastarlo. ``422`` si no es válido o venció."""
    PasswordCodeService(db).verify_code_for(user_id, payload.code, account)
    return MessageResponse(message="Código correcto. Ya puedes escribir la contraseña nueva.")


@router.post(
    "/{user_id}/password/reset",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    dependencies=_ADMIN,
)
def reset_user_password(
    user_id: int, payload: CodeResetRequest, account: CurrentAccount, db: DbSession
) -> Response:
    """Cambia la contraseña con el código y cierra las sesiones de esa cuenta."""
    PasswordCodeService(db).reset_password_for(
        user_id, payload.code, payload.password.get_secret_value(), account
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
def reactivate_user(user_id: int, account: CurrentAccount, db: DbSession) -> UserResponse:
    return UserService(db).reactivate_user(user_id, account)


@router.delete(
    "/{user_id}/permanent",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=_ADMIN,
)
def delete_user_permanently(user_id: int, account: CurrentAccount, db: DbSession) -> None:
    """Borra la cuenta ya desactivada. Queda en el registro de eliminaciones."""
    UserService(db).delete_user_permanently(user_id, account)
