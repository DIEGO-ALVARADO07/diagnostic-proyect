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
- Cada cambio queda en la auditoría; al editar un rol, con los permisos que se
  agregaron y quitaron.
"""

import re
import unicodedata

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.exceptions import ConflictError, InvalidDataError, NotFoundError
from modules.audit.recorder import Detail, changes, detail, info, record_event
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

    def create_role(self, payload: RoleCreateRequest, actor: Account) -> RoleResponse:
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
        self._commit("role.create", actor, role, detail(facts=info({
            "Código": role.code,
            "Descripción": role.description,
            "Inicia sesión": role.can_login,
            "Permisos": [permission.name for permission in role.permissions],
        })))
        return self._role_response(role)

    def update_role(
        self, role_id: int, payload: RoleUpdateRequest, actor: Account
    ) -> RoleResponse:
        role = self._role(role_id)
        if role.is_superadmin and (
            payload.permission_ids is not None or payload.can_login is not None
        ):
            raise InvalidDataError(
                "El superadmin tiene todos los permisos y siempre inicia sesión."
            )
        before = (role.name, role.description, role.can_login, {p.name for p in role.permissions})
        if payload.name is not None:
            role.name = payload.name
        if payload.description is not None:
            role.description = payload.description or None
        if payload.can_login is not None:
            role.can_login = payload.can_login
        if payload.permission_ids is not None:
            role.permissions = self._active_permissions(payload.permission_ids)
        granted = {p.name for p in role.permissions}
        self._commit("role.update", actor, role, detail(
            changes({
                "Nombre": (before[0], role.name),
                "Descripción": (before[1], role.description),
                "Inicia sesión": (before[2], role.can_login),
            }),
            info({
                "Permisos agregados": sorted(granted - before[3]) or None,
                "Permisos quitados": sorted(before[3] - granted) or None,
            }),
        ))
        return self._role_response(role)

    def deactivate_role(self, role_id: int, actor: Account) -> None:
        role = self._role(role_id)
        if role.is_superadmin:
            raise ConflictError("El rol superadmin no se desactiva.")
        if not role.is_active:
            raise ConflictError("El rol ya está desactivado.")
        # Sus cuentas dejan de poder entrar desde la siguiente petición.
        role.deactivate(actor.id)
        self._commit("role.deactivate", actor, role)

    def reactivate_role(self, role_id: int, actor: Account) -> RoleResponse:
        role = self._role(role_id)
        if role.is_active:
            raise ConflictError("El rol ya está activo.")
        role.reactivate()
        self._commit("role.reactivate", actor, role)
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

    def create_permission(
        self, payload: PermissionCreateRequest, actor: Account
    ) -> PermissionResponse:
        code = code_from_name(payload.name, 50)
        if self.permissions.get_by_code(code) is not None:
            raise ConflictError(f"Ya existe un permiso con el código «{code}».")
        permission = Permission(
            code=code, name=payload.name, description=payload.description, is_system=False
        )
        self.permissions.add(permission)
        self._commit("permission.create", actor, permission, detail(facts=info({
            "Código": permission.code, "Descripción": permission.description,
        })))
        return PermissionResponse.model_validate(permission)

    def update_permission(
        self, permission_id: int, payload: PermissionUpdateRequest, actor: Account
    ) -> PermissionResponse:
        permission = self._permission(permission_id)
        before = (permission.name, permission.description)
        if payload.name is not None:
            permission.name = payload.name
        if payload.description is not None:
            permission.description = payload.description or None
        self._commit("permission.update", actor, permission, detail(changes({
            "Nombre": (before[0], permission.name),
            "Descripción": (before[1], permission.description),
        })))
        return PermissionResponse.model_validate(permission)

    def deactivate_permission(self, permission_id: int, actor: Account) -> None:
        permission = self._permission(permission_id)
        if permission.is_system:
            raise ConflictError("Los permisos del sistema no se desactivan.")
        if not permission.is_active:
            raise ConflictError("El permiso ya está desactivado.")
        permission.deactivate(actor.id)
        self._commit("permission.deactivate", actor, permission)

    def reactivate_permission(self, permission_id: int, actor: Account) -> PermissionResponse:
        permission = self._permission(permission_id)
        if permission.is_active:
            raise ConflictError("El permiso ya está activo.")
        permission.reactivate()
        self._commit("permission.reactivate", actor, permission)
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

    def _commit(
        self,
        audit_action: str | None = None,
        actor: Account | None = None,
        target: Role | Permission | None = None,
        audit_detail: Detail | None = None,
    ) -> None:
        """Guarda; con ``audit_action``, también la acción en la auditoría."""
        try:
            if audit_action is not None and target is not None:
                self.db.flush()
                record_event(
                    self.db, audit_action, actor,
                    target_type="role" if isinstance(target, Role) else "permission",
                    target_id=target.id,
                    target_label=f"{target.name} ({target.code})",
                    detail=audit_detail,
                )
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("Ya existe un registro con esos datos.") from None
