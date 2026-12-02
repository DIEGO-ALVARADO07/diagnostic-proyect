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
from modules.security.repositories.role_repository import PermissionRepository, RoleRepository


def is_superadmin(account: Account) -> bool:
    return account.role == RoleCode.SUPERADMIN


def has_permission(db: Session, account: Account, permission: PermissionCode) -> bool:
    if is_superadmin(account):
        return True
    return RoleRepository(db).role_has_permission(account.role, permission)


def has_any_permission(
    db: Session, account: Account, permissions: tuple[PermissionCode, ...]
) -> bool:
    return any(has_permission(db, account, permission) for permission in permissions)


def permission_codes(db: Session, account: Account) -> list[str]:
    """Códigos de lo que la cuenta puede hacer, para armar su menú y sus botones.

    El superadmin tiene todos los del sistema y los propios que estén activos.
    """
    if is_superadmin(account):
        codes = {code.value for code in PermissionCode}
        codes.update(permission.code for permission in PermissionRepository(db).list(active=True))
        return sorted(codes)
    return RoleRepository(db).permission_codes(account.role)
