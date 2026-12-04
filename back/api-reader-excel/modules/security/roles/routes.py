"""Roles y permisos.

Ver, crear, editar y desactivar pide ``manage_roles``. Ver los desactivados,
reactivarlos y eliminarlos permanentemente es solo del superadmin.
"""

from fastapi import APIRouter, Depends, status

from core.db_session import DbSession
from modules.security.dependencies import (
    CurrentAccount,
    require_permission,
    require_superadmin,
)
from modules.security.dtos.requests.roles import (
    PermissionCreateRequest,
    PermissionUpdateRequest,
    RoleCreateRequest,
    RoleUpdateRequest,
)
from modules.security.dtos.responses.roles import PermissionResponse, RoleResponse
from modules.security.entities.permission import PermissionCode
from modules.security.services.role_service import RoleService

_MANAGE = [Depends(require_permission(PermissionCode.MANAGE_ROLES))]
_ADMIN = [Depends(require_superadmin)]

roles_router = APIRouter(prefix="/roles", tags=["roles"])
permissions_router = APIRouter(prefix="/permissions", tags=["roles"])


@roles_router.get("", response_model=list[RoleResponse], dependencies=_MANAGE)
def list_roles(db: DbSession) -> list[RoleResponse]:
    return RoleService(db).list_roles(active=True)


@roles_router.get("/inactive", response_model=list[RoleResponse], dependencies=_ADMIN)
def list_inactive_roles(db: DbSession) -> list[RoleResponse]:
    return RoleService(db).list_roles(active=False)


@roles_router.post(
    "", response_model=RoleResponse, status_code=status.HTTP_201_CREATED, dependencies=_MANAGE
)
def create_role(
    payload: RoleCreateRequest, account: CurrentAccount, db: DbSession
) -> RoleResponse:
    return RoleService(db).create_role(payload, account)


@roles_router.patch("/{role_id}", response_model=RoleResponse, dependencies=_MANAGE)
def update_role(
    role_id: int, payload: RoleUpdateRequest, account: CurrentAccount, db: DbSession
) -> RoleResponse:
    return RoleService(db).update_role(role_id, payload, account)


@roles_router.delete(
    "/{role_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=_MANAGE
)
def deactivate_role(role_id: int, account: CurrentAccount, db: DbSession) -> None:
    """Eliminar = desactivar. Sus cuentas dejan de poder entrar."""
    RoleService(db).deactivate_role(role_id, account)


@roles_router.post("/{role_id}/reactivate", response_model=RoleResponse, dependencies=_ADMIN)
def reactivate_role(role_id: int, account: CurrentAccount, db: DbSession) -> RoleResponse:
    return RoleService(db).reactivate_role(role_id, account)


@roles_router.delete(
    "/{role_id}/permanent", status_code=status.HTTP_204_NO_CONTENT, dependencies=_ADMIN
)
def delete_role_permanently(role_id: int, account: CurrentAccount, db: DbSession) -> None:
    RoleService(db).delete_role_permanently(role_id, account)


@permissions_router.get("", response_model=list[PermissionResponse], dependencies=_MANAGE)
def list_permissions(db: DbSession) -> list[PermissionResponse]:
    return RoleService(db).list_permissions(active=True)


@permissions_router.get(
    "/inactive", response_model=list[PermissionResponse], dependencies=_ADMIN
)
def list_inactive_permissions(db: DbSession) -> list[PermissionResponse]:
    return RoleService(db).list_permissions(active=False)


@permissions_router.post(
    "",
    response_model=PermissionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=_MANAGE,
)
def create_permission(
    payload: PermissionCreateRequest, account: CurrentAccount, db: DbSession
) -> PermissionResponse:
    return RoleService(db).create_permission(payload, account)


@permissions_router.patch(
    "/{permission_id}", response_model=PermissionResponse, dependencies=_MANAGE
)
def update_permission(
    permission_id: int, payload: PermissionUpdateRequest, account: CurrentAccount, db: DbSession
) -> PermissionResponse:
    return RoleService(db).update_permission(permission_id, payload, account)


@permissions_router.delete(
    "/{permission_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=_MANAGE
)
def deactivate_permission(permission_id: int, account: CurrentAccount, db: DbSession) -> None:
    RoleService(db).deactivate_permission(permission_id, account)


@permissions_router.post(
    "/{permission_id}/reactivate", response_model=PermissionResponse, dependencies=_ADMIN
)
def reactivate_permission(
    permission_id: int, account: CurrentAccount, db: DbSession
) -> PermissionResponse:
    return RoleService(db).reactivate_permission(permission_id, account)


@permissions_router.delete(
    "/{permission_id}/permanent", status_code=status.HTTP_204_NO_CONTENT, dependencies=_ADMIN
)
def delete_permission_permanently(
    permission_id: int, account: CurrentAccount, db: DbSession
) -> None:
    RoleService(db).delete_permission_permanently(permission_id, account)
