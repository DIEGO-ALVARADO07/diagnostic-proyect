from pydantic import BaseModel, Field, field_validator


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(value.split())
    return cleaned


class RoleCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=255)
    can_login: bool = True
    permission_ids: list[int] = Field(default_factory=list)

    _clean_text = field_validator("name", "description")(_clean)


class RoleUpdateRequest(BaseModel):
    """Campos en ``None`` quedan como están. El código del rol no cambia."""

    name: str | None = Field(default=None, min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=255)
    can_login: bool | None = None
    permission_ids: list[int] | None = None

    _clean_text = field_validator("name", "description")(_clean)


class PermissionCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=255)

    _clean_text = field_validator("name", "description")(_clean)


class PermissionUpdateRequest(BaseModel):
    """Solo nombre y descripción: el código no cambia."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=255)

    _clean_text = field_validator("name", "description")(_clean)
