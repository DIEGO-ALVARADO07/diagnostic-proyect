import re

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator


def _normalize_email(value: str) -> str:
    normalized = value.strip().casefold()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
        raise ValueError("El correo electrónico no tiene un formato válido.")
    return normalized


class UserCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=80, pattern=r"^[A-Za-z0-9._-]+$")
    email: str = Field(min_length=3, max_length=255)
    full_name: str = Field(min_length=1, max_length=200)
    password: SecretStr = Field(min_length=12, max_length=256)
    role: str = Field(min_length=1, max_length=30)
    """Código del rol (``directivo``, ``decano``…). El servicio revisa que exista."""
    faculty_ids: list[int] = Field(default_factory=list)
    """Solo para decanos: sus facultades."""
    program_ids: list[int] = Field(default_factory=list)
    """Solo para directores de programa: sus programas."""

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.strip().casefold()

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        return value.strip()

    @field_validator("role")
    @classmethod
    def normalize_role(cls, value: str) -> str:
        return value.strip().casefold()


class ProfileUpdateRequest(BaseModel):
    """Mi perfil: nombre y correo. La contraseña propia solo se cambia con
    un código enviado al correo (``/auth/password/...``); por eso aquí no va."""

    model_config = ConfigDict(extra="forbid")

    email: str | None = Field(default=None, min_length=3, max_length=255)
    full_name: str | None = Field(default=None, min_length=1, max_length=200)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        return _normalize_email(value) if value is not None else None

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class UserUpdateRequest(ProfileUpdateRequest):
    password: SecretStr | None = Field(default=None, min_length=12, max_length=256)
    """Solo el superadmin, para otra cuenta (por ejemplo, si la persona no
    puede recibir el código). Nadie cambia la suya por aquí."""
    username: str | None = Field(
        default=None, min_length=3, max_length=80, pattern=r"^[A-Za-z0-9._-]+$"
    )
    role: str | None = Field(default=None, min_length=1, max_length=30)
    faculty_ids: list[int] | None = None
    """``None`` deja las facultades como están."""
    program_ids: list[int] | None = None
    """``None`` deja los programas como están."""

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str | None) -> str | None:
        return value.strip().casefold() if value is not None else None

    @field_validator("role")
    @classmethod
    def normalize_role(cls, value: str | None) -> str | None:
        return value.strip().casefold() if value is not None else None
