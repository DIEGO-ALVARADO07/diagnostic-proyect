from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    full_name: str
    role: str
    """Código del rol (``director_curriculo``)."""
    role_name: str
    """Nombre visible del rol (``Director de currículo``)."""
    is_active: bool
    faculty_ids: list[int]
    program_ids: list[int]
    deactivated_at: datetime | None = None


class MyProfileResponse(UserResponse):
    """El perfil propio, con los permisos de su rol (el frontend arma el menú con ellos)."""

    permissions: list[str]
