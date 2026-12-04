from datetime import timedelta

from sqlalchemy.orm import Session

from core.exceptions import AuthenticationError
from core.orm import utcnow
from modules.audit.recorder import detail, info, record_event
from modules.security.dependencies import can_log_in
from modules.security.dtos.requests.auth import LoginRequest
from modules.security.dtos.responses.auth import LoginResponse
from modules.security.dtos.responses.users import UserResponse
from modules.security.entities import AccessToken
from modules.security.repositories.account_repository import AccountRepository
from modules.security.repositories.token_repository import TokenRepository
from modules.security.security import (
    create_access_token,
    hash_access_token,
    verify_password,
)

ACCESS_TOKEN_TTL_MINUTES = 480


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.accounts = AccountRepository(db)
        self.tokens = TokenRepository(db)

    def login(self, payload: LoginRequest) -> LoginResponse:
        """Entra con usuario y contraseña.

        Una cuenta desactivada, o con un rol desactivado o que no inicia sesión
        (``estudiante``), recibe el mismo mensaje que una contraseña errada:
        así no se revela qué cuentas existen. La auditoría sí guarda el motivo.
        """
        username = payload.username.strip().casefold()
        account = self.accounts.get_by_username(username)
        password_ok = verify_password(
            payload.password.get_secret_value(),
            account.password_hash if account is not None else "",
        )
        if account is None or not password_ok or not can_log_in(account):
            if account is None:
                reason = "El usuario no existe"
            elif not password_ok:
                reason = "Contraseña incorrecta"
            else:
                reason = "La cuenta o su rol está desactivado, o el rol no inicia sesión"
            record_event(
                self.db,
                "session.login_failed",
                account,
                actor_name=username,
                success=False,
                detail=detail(facts=info({"Usuario escrito": username, "Motivo": reason})),
            )
            self.db.commit()
            raise AuthenticationError("Usuario o contraseña incorrectos.")

        raw_token = create_access_token()
        self.tokens.add(
            AccessToken(
                user_id=account.id,
                token_hash=hash_access_token(raw_token),
                expires_at=utcnow() + timedelta(minutes=ACCESS_TOKEN_TTL_MINUTES),
            )
        )
        record_event(self.db, "session.login", account)
        self.db.commit()
        return LoginResponse(
            access_token=raw_token,
            expires_in=ACCESS_TOKEN_TTL_MINUTES * 60,
            user=UserResponse.model_validate(account),
        )

    def logout(self, token: AccessToken) -> None:
        token.revoked = True
        record_event(self.db, "session.logout", self.accounts.get(token.user_id))
        self.db.commit()
