from pydantic import BaseModel, Field, SecretStr


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: SecretStr = Field(min_length=1)


class PasswordCodeRequest(BaseModel):
    """Pedir el código para cambiar la contraseña."""

    email: str = Field(min_length=3, max_length=255)


class PasswordCodeVerifyRequest(PasswordCodeRequest):
    code: str = Field(pattern=r"^\s*\d{6}\s*$")
    """Los 6 dígitos que llegaron al correo."""


class PasswordResetRequest(PasswordCodeVerifyRequest):
    password: SecretStr = Field(min_length=12, max_length=256)


class CodeRequest(BaseModel):
    """El superadmin, para otra cuenta: el código que la persona le dictó."""

    code: str = Field(pattern=r"^\s*\d{6}\s*$")


class CodeResetRequest(CodeRequest):
    password: SecretStr = Field(min_length=12, max_length=256)
