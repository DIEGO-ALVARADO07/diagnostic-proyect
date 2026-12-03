from fastapi import APIRouter, Response, status

from core.db_session import DbSession
from modules.security.dependencies import CurrentToken
from modules.security.dtos.requests.auth import (
    LoginRequest,
    PasswordCodeRequest,
    PasswordCodeVerifyRequest,
    PasswordResetRequest,
)
from modules.security.dtos.responses.auth import LoginResponse, MessageResponse
from modules.security.services.auth_service import AuthService
from modules.security.services.password_code_service import PasswordCodeService

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: DbSession) -> LoginResponse:
    return AuthService(db).login(payload)


# --- Cambiar la contraseña con un código enviado al correo ------------------
# Son públicas: las usan el login ("¿Olvidaste tu contraseña?") y Mi perfil.


@router.post(
    "/password/code",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def request_password_code(payload: PasswordCodeRequest, db: DbSession) -> MessageResponse:
    """Envía un código al correo de una cuenta activa.

    ``404`` si el correo no es de ninguna cuenta activa (no se envía nada).
    """
    return MessageResponse(message=PasswordCodeService(db).request_code(payload.email))


@router.post("/password/verify", response_model=MessageResponse)
def verify_password_code(payload: PasswordCodeVerifyRequest, db: DbSession) -> MessageResponse:
    """Confirma el código sin gastarlo. ``422`` si no es válido o venció."""
    PasswordCodeService(db).verify_code(payload.email, payload.code)
    return MessageResponse(message="Código correcto. Ya puedes escribir tu contraseña nueva.")


@router.post("/password/reset", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(payload: PasswordResetRequest, db: DbSession) -> Response:
    """Cambia la contraseña con el código y cierra todas las sesiones de la cuenta."""
    PasswordCodeService(db).reset_password(
        payload.email, payload.code, payload.password.get_secret_value()
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    token: CurrentToken, db: DbSession
) -> Response:
    AuthService(db).logout(token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
