from sqlalchemy import func, select
from sqlalchemy.orm import Session

from modules.security.entities.account import Account
from modules.security.entities.permission import Permission
from modules.security.entities.role import Role, RolePermission


class RoleRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, role_id: int) -> Role | None:
        return self.db.get(Role, role_id)

    def get_by_code(self, code: str) -> Role | None:
        return self.db.scalar(select(Role).where(Role.code == code))

    def list(self, active: bool) -> list[Role]:
        return list(
            self.db.scalars(
                select(Role).where(Role.is_active.is_(active)).order_by(Role.name)
            )
        )

    def role_has_permission(self, role_code: str, permission_code: str) -> bool:
        """El rol y el permiso deben estar activos, y el permiso asignado al rol."""
        statement = (
            select(RolePermission.role_id)
            .join(Role, Role.id == RolePermission.role_id)
            .join(Permission, Permission.id == RolePermission.permission_id)
            .where(
                Role.code == role_code,
                Role.is_active.is_(True),
                Permission.code == permission_code,
                Permission.is_active.is_(True),
            )
            .limit(1)
        )
        return self.db.scalar(statement) is not None

    def permission_codes(self, role_code: str) -> list[str]:
        """Códigos de los permisos activos del rol, si el rol está activo."""
        statement = (
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .join(Role, Role.id == RolePermission.role_id)
            .where(
                Role.code == role_code,
                Role.is_active.is_(True),
                Permission.is_active.is_(True),
            )
            .order_by(Permission.code)
        )
        return list(self.db.scalars(statement))

    def count_accounts(self, role_code: str) -> int:
        """Cuentas con este rol, activas o desactivadas."""
        return (
            self.db.scalar(
                select(func.count()).select_from(Account).where(Account.role == role_code)
            )
            or 0
        )

    def add(self, role: Role) -> None:
        self.db.add(role)

    def delete(self, role: Role) -> None:
        self.db.delete(role)


class PermissionRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, permission_id: int) -> Permission | None:
        return self.db.get(Permission, permission_id)

    def get_by_code(self, code: str) -> Permission | None:
        return self.db.scalar(select(Permission).where(Permission.code == code))

    def get_many(self, permission_ids: list[int]) -> list[Permission]:
        if not permission_ids:
            return []
        return list(
            self.db.scalars(select(Permission).where(Permission.id.in_(permission_ids)))
        )

    def list(self, active: bool) -> list[Permission]:
        return list(
            self.db.scalars(
                select(Permission)
                .where(Permission.is_active.is_(active))
                .order_by(Permission.name)
            )
        )

    def count_roles(self, permission_id: int) -> int:
        return (
            self.db.scalar(
                select(func.count())
                .select_from(RolePermission)
                .where(RolePermission.permission_id == permission_id)
            )
            or 0
        )

    def add(self, permission: Permission) -> None:
        self.db.add(permission)

    def delete(self, permission: Permission) -> None:
        self.db.delete(permission)
