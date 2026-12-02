"""Quién puede hacer qué: la única regla de permisos del sistema.

- El **superadmin** puede todo, siempre (no depende de la tabla, para que
  nadie lo deje sin acceso desde la interfaz).
- Los demás, lo que digan ``role_permissions`` de su rol, si el rol y el
  permiso están activos.
"""

from sqlalchemy.orm import Session

from modules.security.entities.account import Account
from modules.security.entities.permission import PermissionCode
from modules.security.entities.role import RoleCode
from modules.security.repositories.role_repository import RoleRepository


def is_superadmin(account: Account) -> bool:
    return account.role == RoleCode.SUPERADMIN


def has_permission(db: Session, account: Account, permission: PermissionCode) -> bool:
    if is_superadmin(account):
        return True
    return RoleRepository(db).role_has_permission(account.role, permission)
