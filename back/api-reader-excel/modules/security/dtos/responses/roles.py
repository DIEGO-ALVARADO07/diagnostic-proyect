from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: str | None
    is_system: bool
    """Del sistema: las rutas lo revisan, así que su código no cambia ni se borra."""
    is_active: bool
    deactivated_at: datetime | None


class RoleResponse(BaseModel):
    id: int
    code: str
    name: str
    description: str | None
    can_login: bool
    is_system: bool
    is_active: bool
    deactivated_at: datetime | None
    permission_ids: list[int]
    account_count: int
    """Cuentas con este rol, activas o no. Con cuentas no se elimina permanentemente."""
