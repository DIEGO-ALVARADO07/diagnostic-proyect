"""Roles y permisos administrados desde la interfaz (solo superadmin).

Reglas:
- El código de un rol o permiso nuevo sale de su nombre ("Coordinador de
  bienestar" → ``coordinador_de_bienestar``) y no cambia después.
- El rol **superadmin** no se desactiva, no se borra y sus permisos no se
  editan: los tiene todos siempre.
- Roles y permisos **del sistema** no se eliminan permanentemente: el código
  depende de ellos. Un permiso del sistema tampoco se desactiva.
- Eliminar permanentemente solo se puede sobre algo ya desactivado y que no
  esté en uso (un rol sin cuentas, un permiso sin roles). Queda en el
  registro de eliminaciones.
"""

import re
import unicodedata

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.exceptions import ConflictError, InvalidDataError, NotFoundError
from modules.audit.repository import record_permanent_deletion
from modules.security.dtos.requests.roles import (
    PermissionCreateRequest,
    PermissionUpdateRequest,
    RoleCreateRequest,
    RoleUpdateRequest,
)
from modules.security.dtos.responses.roles import PermissionResponse, RoleResponse
from modules.security.entities import Account
from modules.security.entities.permission import Permission
from modules.security.entities.role import Role
from modules.security.repositories.role_repository import (
    PermissionRepository,
    RoleRepository,
)

ROLE_NOT_FOUND = "Rol no encontrado."
PERMISSION_NOT_FOUND = "Permiso no encontrado."


def code_from_name(name: str, max_length: int) -> str:
    """Código en minúsculas, sin tildes y con ``_``: "Decano Ñ" → ``decano_n``."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    code = re.sub(r"[^a-z0-9]+", "_", ascii_name.casefold()).strip("_")
    code = code[:max_length].rstrip("_")
    if not code:
        raise InvalidDataError("El nombre debe tener letras o números.")
    return code


class RoleService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.roles = RoleRepository(db)
        self.permissions = PermissionRepository(db)

    # --- Roles -------------------------------------------------------------

    def list_roles(self, active: bool) -> list[RoleResponse]:
        return [self._role_response(role) for role in self.roles.list(active)]

    def create_role(self, payload: RoleCreateRequest) -> RoleResponse:
        code = code_from_name(payload.name, 30)
        if self.roles.get_by_code(code) is not None:
            raise ConflictError(f"Ya existe un rol con el código «{code}».")
        role = Role(
            code=code,
            name=payload.name,
            description=payload.description,
            can_login=payload.can_login,
            is_system=False,
            permissions=self._active_permissions(payload.permission_ids),
        )
        self.roles.add(role)
        self._commit()
        return self._role_response(role)

    def update_role(self, role_id: int, payload: RoleUpdateRequest) -> RoleResponse:
        role = self._role(role_id)
        if role.is_superadmin and (
            payload.permission_ids is not None or payload.can_login is not None
        ):
            raise InvalidDataError(
                "El superadmin tiene todos los permisos y siempre inicia sesión."
            )
        if payload.name is not None:
            role.name = payload.name
        if payload.description is not None:
            role.description = payload.description or None
        if payload.can_login is not None:
            role.can_login = payload.can_login
        if payload.permission_ids is not None:
            role.permissions = self._active_permissions(payload.permission_ids)
        self._commit()
        return self._role_response(role)

    def deactivate_role(self, role_id: int, actor: Account) -> None:
        role = self._role(role_id)
        if role.is_superadmin:
            raise ConflictError("El rol superadmin no se desactiva.")
        if not role.is_active:
            raise ConflictError("El rol ya está desactivado.")
        # Sus cuentas dejan de poder entrar desde la siguiente petición.
        role.deactivate(actor.id)
        self._commit()

    def reactivate_role(self, role_id: int) -> RoleResponse:
        role = self._role(role_id)
        if role.is_active:
            raise ConflictError("El rol ya está activo.")
        role.reactivate()
        self._commit()
        return self._role_response(role)

    def delete_role_permanently(self, role_id: int, actor: Account) -> None:
        role = self._role(role_id)
        if role.is_active:
            raise ConflictError("Primero hay que desactivar el rol.")
        if role.is_system:
            raise ConflictError("Los roles del sistema no se eliminan permanentemente.")
        accounts = self.roles.count_accounts(role.code)
        if accounts:
            raise ConflictError(
                f"Este rol tiene {accounts} cuenta(s); cámbialas de rol primero."
            )
        record_permanent_deletion(self.db, "role", role.id, f"{role.name} ({role.code})", actor)
        self.roles.delete(role)
        self._commit()

    # --- Permisos ----------------------------------------------------------

    def list_permissions(self, active: bool) -> list[PermissionResponse]:
        return [
            PermissionResponse.model_validate(p) for p in self.permissions.list(active)
        ]

    def create_permission(self, payload: PermissionCreateRequest) -> PermissionResponse:
        code = code_from_name(payload.name, 50)
        if self.permissions.get_by_code(code) is not None:
            raise ConflictError(f"Ya existe un permiso con el código «{code}».")
        permission = Permission(
            code=code, name=payload.name, description=payload.description, is_system=False
        )
        self.permissions.add(permission)
        self._commit()
        return PermissionResponse.model_validate(permission)

    def update_permission(
        self, permission_id: int, payload: PermissionUpdateRequest
    ) -> PermissionResponse:
        permission = self._permission(permission_id)
        if payload.name is not None:
            permission.name = payload.name
        if payload.description is not None:
            permission.description = payload.description or None
        self._commit()
        return PermissionResponse.model_validate(permission)

    def deactivate_permission(self, permission_id: int, actor: Account) -> None:
        permission = self._permission(permission_id)
        if permission.is_system:
            raise ConflictError("Los permisos del sistema no se desactivan.")
        if not permission.is_active:
            raise ConflictError("El permiso ya está desactivado.")
        permission.deactivate(actor.id)
        self._commit()

    def reactivate_permission(self, permission_id: int) -> PermissionResponse:
        permission = self._permission(permission_id)
        if permission.is_active:
            raise ConflictError("El permiso ya está activo.")
        permission.reactivate()
        self._commit()
        return PermissionResponse.model_validate(permission)

    def delete_permission_permanently(self, permission_id: int, actor: Account) -> None:
        permission = self._permission(permission_id)
        if permission.is_active:
            raise ConflictError("Primero hay que desactivar el permiso.")
        if permission.is_system:
            raise ConflictError("Los permisos del sistema no se eliminan.")
        roles = self.permissions.count_roles(permission.id)
        if roles:
            raise ConflictError(
                f"Este permiso está asignado a {roles} rol(es); quítalo primero."
            )
        record_permanent_deletion(
            self.db, "permission", permission.id, f"{permission.name} ({permission.code})", actor
        )
        self.permissions.delete(permission)
        self._commit()

    # --- Ayudas ------------------------------------------------------------

    def _role(self, role_id: int) -> Role:
        role = self.roles.get(role_id)
        if role is None:
            raise NotFoundError(ROLE_NOT_FOUND)
        return role

    def _permission(self, permission_id: int) -> Permission:
        permission = self.permissions.get(permission_id)
        if permission is None:
            raise NotFoundError(PERMISSION_NOT_FOUND)
        return permission

    def _active_permissions(self, permission_ids: list[int]) -> list[Permission]:
        wanted = set(permission_ids)
        found = self.permissions.get_many(list(wanted))
        if len(found) != len(wanted) or not all(p.is_active for p in found):
            raise InvalidDataError("Algún permiso no existe o está desactivado.")
        return found

    def _role_response(self, role: Role) -> RoleResponse:
        return RoleResponse(
            id=role.id,
            code=role.code,
            name=role.name,
            description=role.description,
            can_login=role.can_login,
            is_system=role.is_system,
            is_active=role.is_active,
            deactivated_at=role.deactivated_at,
            permission_ids=[p.id for p in role.permissions],
            account_count=self.roles.count_accounts(role.code),
        )

    def _commit(self) -> None:
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("Ya existe un registro con esos datos.") from None
