"""Entidades del módulo de seguridad: cuentas, roles, permisos y sesiones.

Importar este paquete registra también las tablas a las que apuntan sus
llaves (facultades, programas, el registro de eliminaciones y la auditoría),
para que ``Base.metadata.create_all`` funcione con solo importar las cuentas.
"""

from modules.audit.entities import AuditEvent, DeletionRecord
from modules.security.entities.access_token import AccessToken
from modules.security.entities.account import Account, AccountFaculty, AccountProgram
from modules.security.entities.password_code import PasswordCode
from modules.security.entities.permission import Permission, PermissionCode
from modules.security.entities.role import Role, RoleCode, RolePermission

__all__ = [
    "AccessToken",
    "Account",
    "AccountFaculty",
    "AccountProgram",
    "AuditEvent",
    "DeletionRecord",
    "PasswordCode",
    "Permission",
    "PermissionCode",
    "Role",
    "RoleCode",
    "RolePermission",
]
